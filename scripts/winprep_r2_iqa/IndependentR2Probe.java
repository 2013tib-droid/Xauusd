import com.dukascopy.api.IConsole;
import com.dukascopy.api.IContext;
import com.dukascopy.api.IHistory;
import com.dukascopy.api.ITick;
import com.dukascopy.api.Instrument;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Stream;

/**
 * Independent R2 delta-audit probe for the JForex desktop exporter's retained commitment.
 * Synthetic mocked history only: no JForex client, session, account, credential or market data.
 *
 * Usage:
 *   java IndependentR2Probe OUT tamper   -> builds tampered exports, writes OUT/expect.tsv for the Python cross-check
 *   java IndependentR2Probe OUT resume   -> restarts every tampered export and checks history calls and bytes
 *   java IndependentR2Probe OUT cuts P.. -> publication-cut sweep (requires the cut-instrumented exporter copy)
 *
 * Each line: CASE id | expected | actual | PASS/FAIL, CHECK id | PASS/FAIL, or OBSERVED (documented limitation).
 */
public class IndependentR2Probe {
    static final String PILOT = "ACQUIRE-BOUNDED-PILOT";
    static final String FULL = "ACQUIRE-2020-01-TO-2026-11";
    static final String SESSION = "5a0c3f8e-2b1d-4e6f-9a7b-3c2d1e0f9a8b";
    static final String PS = "2020-01-15T14:00:00Z", PE = "2020-01-15T15:00:00Z";
    static final String FS = "2020-02-01T00:00:00Z", FE = "2020-03-01T00:00:00Z";
    static final long HOUR = 3_600_000L;
    static int failures = 0;
    static Path files, approvals, out;
    static final StringBuilder expectations = new StringBuilder();

    public static void main(String[] args) throws Exception {
        out = Files.createDirectories(Paths.get(args[0])).toRealPath();
        files = Files.createDirectories(out.resolve("files")).toRealPath();
        approvals = Files.createDirectories(out.resolve("approvals")).toRealPath();
        switch (args[1]) {
            case "tamper": tamper(); break;
            case "resume": resume(); break;
            case "cuts": cuts(java.util.Arrays.copyOfRange(args, 2, args.length)); break;
            default: throw new IllegalArgumentException(args[1]);
        }
        System.out.println(failures == 0 ? "IQA-R2-JF: all expectations met" : "IQA-R2-JF: " + failures + " FAILED");
        if (failures != 0) System.exit(1);
    }

    // ------------------------------------------------------------------ harness

    static final class Result {
        final List<Long> calls = new ArrayList<>();
        String status = "-";
        boolean ok;
    }

    static String key(long from) {
        return String.format(Locale.ROOT, "%013d_%013d", from, from + HOUR);
    }

    static long ms(String iso) {
        return Instant.parse(iso).toEpochMilli();
    }

    static Path dir(String folder) {
        return files.resolve(folder);
    }

    static Path store(String folder) {
        return files.resolve(folder + ".jforex-commitment");
    }

    static void approve(String folder, String stage, String start, String end) throws IOException {
        String token = stage.equals("Full") ? FULL : PILOT;
        String body = "schema=1\nsource=JForex\nsymbol=XAU/USD\nenvironment=DEMO\nstage=" + stage
                + "\napproval=" + token + "\nroot=" + files + "\nfolder=" + folder
                + "\nstart_epoch_ms=" + ms(start) + "\nend_epoch_ms=" + ms(end)
                + "\nchunk_ms=3600000\nsession_id=" + SESSION + "\nclient_build=4.1.0\napi_version=2.13.99\n";
        Files.write(approvals.resolve(folder + ".approval"), body.getBytes(StandardCharsets.UTF_8));
    }

    /** Runs the exporter until the mocked provider has served {@code budget} requests. */
    static Result run(String folder, String stage, String start, String end, int budget) throws Exception {
        JForexHistoryExport exporter = new JForexHistoryExport();
        exporter.startUtc = start;
        exporter.endUtc = end;
        exporter.folder = folder;
        exporter.environment = "DEMO";
        exporter.clientBuild = "4.1.0";
        exporter.apiVersion = "2.13.99";
        exporter.sessionId = SESSION;
        exporter.stage = stage;
        exporter.approvalFile = approvals.resolve(folder + ".approval").toString();
        Result result = new Result();
        IHistory history = proxy(IHistory.class, (o, m, a) -> {
            if (!m.getName().equals("getTicks")) throw new AssertionError("history API " + m.getName());
            long time = (Long) a[1];
            result.calls.add(time);
            return Collections.singletonList(proxy(ITick.class, (t, f, ignored) -> {
                switch (f.getName()) {
                    case "getTime": return time + 1_000;
                    case "getBid": return 2000.0 + (time / HOUR) % 7;
                    case "getAsk": return 2000.5 + (time / HOUR) % 7;
                    case "getBidVolume": return 1.0;
                    case "getAskVolume": return 1.0;
                    default: throw new AssertionError(f.getName());
                }
            }));
        });
        ByteArrayOutputStream log = new ByteArrayOutputStream();
        PrintStream stream = new PrintStream(log, true, "UTF-8");
        IConsole console = proxy(IConsole.class, (o, m, a) -> stream);
        IContext context = proxy(IContext.class, (o, m, a) -> {
            switch (m.getName()) {
                case "getSubscribedInstruments": return Collections.singleton(Instrument.XAUUSD);
                case "getFilesDir": return files.toFile();
                case "getConsole": return console;
                case "getHistory": return history;
                case "isStopped": return result.calls.size() >= budget;
                case "stop": return null;
                default: throw new AssertionError(m.getName());
            }
        });
        exporter.onStart(context);
        String text = log.toString("UTF-8").trim();
        result.ok = text.startsWith("HDR2 private folder");
        result.status = result.ok ? "OK" : (text.isEmpty() ? "-" : text.split("\n")[0]);
        return result;
    }

    static Result full(String folder, int budget) throws Exception {
        return run(folder, "Full", FS, FE, budget);
    }

    static Result pilot(String folder) throws Exception {
        return run(folder, "Pilot", PS, PE, 1);
    }

    static void expect(String name, Result r, int calls, boolean ok) {
        boolean pass = r.calls.size() == calls && r.ok == ok;
        if (!pass) failures++;
        System.out.println("CASE " + name + " | expected calls=" + calls + (ok ? " accepted" : " refused")
                + " | actual calls=" + r.calls.size() + " status=" + r.status + " | " + (pass ? "PASS" : "FAIL"));
    }

    static void check(String name, boolean condition) {
        if (!condition) failures++;
        System.out.println("CHECK " + name + " | " + (condition ? "PASS" : "FAIL"));
    }

    /** Records what the Python inventory must do with this folder (normal review, launcher recovery). */
    static void python(String folder, String normal, String recovery) {
        expectations.append(folder).append('\t').append(normal).append('\t').append(recovery).append('\n');
    }

    static Map<String, String> bytes(Path... roots) throws IOException {
        Map<String, String> map = new TreeMap<>();
        for (Path root : roots) {
            if (!Files.exists(root)) continue;
            try (Stream<Path> walk = Files.walk(root)) {
                for (Path p : (Iterable<Path>) walk::iterator) {
                    if (Files.isRegularFile(p) && !p.getFileName().toString().equals(".capture.lock")) {
                        map.put(files.relativize(p).toString(), digest(Files.readAllBytes(p)));
                    }
                }
            }
        }
        return map;
    }

    static String digest(byte[] data) {
        try {
            StringBuilder hex = new StringBuilder();
            for (byte b : MessageDigest.getInstance("SHA-256").digest(data)) hex.append(String.format("%02x", b));
            return hex.toString();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    static void delete(Path... paths) throws IOException {
        for (Path p : paths) Files.delete(p);
    }

    static void deleteTree(Path root) throws IOException {
        try (Stream<Path> walk = Files.walk(root)) {
            for (Path p : (Iterable<Path>) walk.sorted(Comparator.reverseOrder())::iterator) Files.delete(p);
        }
    }

    static void copyTree(Path from, Path to) throws IOException {
        try (Stream<Path> walk = Files.walk(from)) {
            for (Path p : (Iterable<Path>) walk::iterator) {
                Path target = to.resolve(from.relativize(p).toString());
                if (Files.isDirectory(p)) Files.createDirectories(target);
                else Files.copy(p, target, StandardCopyOption.COPY_ATTRIBUTES);
            }
        }
    }

    static Path hour(String folder, long from, String suffix) {
        return dir(folder).resolve(key(from) + suffix);
    }

    static Path record(String folder, long from, String suffix) {
        return store(folder).resolve(key(from) + suffix);
    }

    static void dropArtifacts(String folder, long from) throws IOException {
        delete(hour(folder, from, ".receipt"), hour(folder, from, ".sealed"), hour(folder, from, ".csv"));
    }

    // ------------------------------------------------------------------ phase 1: tamper

    static String captureFull(String folder, int hours) throws Exception {
        approve(folder, "Full", FS, FE);
        expect("SETUP " + folder + " captures " + hours + " committed hours", full(folder, hours), hours, true);
        return folder;
    }

    static void tamper() throws Exception {
        long h1 = ms(FS), h2 = h1 + HOUR, h3 = h2 + HOUR;
        long p = ms(PS);

        // Positive control: an untouched three-hour export reviews cleanly.
        python(captureFull("control", 3), "ACCEPT", "ACCEPT");

        dropArtifacts(captureFull("tail-1", 3), h3);
        python("tail-1", "REFUSE", "REFUSE");

        String t2 = captureFull("tail-2", 3);
        dropArtifacts(t2, h3);
        dropArtifacts(t2, h2);
        python(t2, "REFUSE", "REFUSE");

        String all = captureFull("tail-all", 3);
        for (long h : new long[]{h1, h2, h3}) dropArtifacts(all, h);
        python(all, "REFUSE", "REFUSE");

        // One-chunk Pilot, completed, then every receipt removed (request and session kept).
        approve("pilot-receipts", "Pilot", PS, PE);
        expect("SETUP pilot-receipts completes", pilot("pilot-receipts"), 1, true);
        dropArtifacts("pilot-receipts", p);
        python("pilot-receipts", "REFUSE", "REFUSE");

        // Completed Pilot, whole export folder deleted; retained store survives.
        approve("pilot-folder", "Pilot", PS, PE);
        expect("SETUP pilot-folder completes", pilot("pilot-folder"), 1, true);
        deleteTree(dir("pilot-folder"));

        // Completed Pilot, retained store deleted (single-store loss of the commitment itself).
        approve("pilot-store", "Pilot", PS, PE);
        expect("SETUP pilot-store completes", pilot("pilot-store"), 1, true);
        deleteTree(store("pilot-store"));
        python("pilot-store", "REFUSE", "REFUSE");

        approve("pilot-scope", "Pilot", PS, PE);
        expect("SETUP pilot-scope completes", pilot("pilot-scope"), 1, true);
        delete(store("pilot-scope").resolve("scope"));
        python("pilot-scope", "REFUSE", "REFUSE");

        // Store and request.txt both removed while receipts remain (store loss + edited artifact).
        approve("pilot-store-request", "Pilot", PS, PE);
        expect("SETUP pilot-store-request completes", pilot("pilot-store-request"), 1, true);
        deleteTree(store("pilot-store-request"));
        delete(dir("pilot-store-request").resolve("request.txt"));

        // Retained-store-only damage.
        delete(record(captureFull("committed-last", 3), h3, ".committed"));
        python("committed-last", "REFUSE", "ACCEPT");  // exact prepared receipt: legitimate interrupted commit
        String cp = captureFull("committed-prepared-last", 3);
        delete(record(cp, h3, ".committed"), record(cp, h3, ".prepared"));
        python(cp, "REFUSE", "REFUSE");
        delete(record(captureFull("prepared-last", 3), h3, ".prepared"));
        python("prepared-last", "REFUSE", "REFUSE");
        String mid = captureFull("committed-prepared-middle", 3);
        delete(record(mid, h2, ".committed"), record(mid, h2, ".prepared"));
        python(mid, "REFUSE", "REFUSE");

        // Stale combinations.
        String ss = captureFull("stale-store", 2);
        Path saved = out.resolve("saved-stale-store");
        copyTree(store(ss), saved);
        expect("SETUP stale-store third hour", full(ss, 1), 1, true);
        deleteTree(store(ss));
        copyTree(saved, store(ss));
        python(ss, "REFUSE", "REFUSE");

        String sa = captureFull("stale-artifacts", 2);
        Path savedArtifacts = out.resolve("saved-stale-artifacts");
        copyTree(dir(sa), savedArtifacts);
        expect("SETUP stale-artifacts third hour", full(sa, 1), 1, true);
        deleteTree(dir(sa));
        copyTree(savedArtifacts, dir(sa));
        python(sa, "REFUSE", "REFUSE");

        // Coordinated rollback of BOTH stores (documented out-of-model limitation).
        String both = captureFull("rollback-both", 2);
        Path a = out.resolve("saved-both-a"), b = out.resolve("saved-both-b");
        copyTree(dir(both), a);
        copyTree(store(both), b);
        expect("SETUP rollback-both third hour", full(both, 1), 1, true);
        deleteTree(dir(both));
        deleteTree(store(both));
        copyTree(a, dir(both));
        copyTree(b, store(both));
        python(both, "ACCEPT", "ACCEPT");

        // Receipt, seal and CSV rewritten consistently with recomputed checksums (artifact store only).
        String rw = captureFull("rewrite-receipt", 3);
        Path csv = hour(rw, h2, ".csv");
        byte[] forged = new String(Files.readAllBytes(csv), StandardCharsets.UTF_8)
                .replaceFirst("200", "299").getBytes(StandardCharsets.UTF_8);
        check("SETUP rewrite-receipt altered CSV bytes", !java.util.Arrays.equals(forged, Files.readAllBytes(csv)));
        Files.write(csv, forged);
        String[] fields = new String(Files.readAllBytes(hour(rw, h2, ".receipt")), StandardCharsets.UTF_8).trim().split(",");
        fields[5] = Long.toString(forged.length);
        fields[6] = digest(forged);
        String receipt = String.join(",", fields) + "\n";
        Files.write(hour(rw, h2, ".receipt"), receipt.getBytes(StandardCharsets.UTF_8));
        Files.write(hour(rw, h2, ".sealed"), receipt.getBytes(StandardCharsets.UTF_8));
        python(rw, "REFUSE", "REFUSE");

        // Substituted chain head in the middle record (retained store only).
        String sh = captureFull("substituted-head", 3);
        Path rec = record(sh, h2, ".committed");
        String[] parts = new String(Files.readAllBytes(rec), StandardCharsets.UTF_8).trim().split(" ");
        parts[2] = digest("substitute".getBytes(StandardCharsets.UTF_8));
        Files.write(rec, (String.join(" ", parts) + "\n").getBytes(StandardCharsets.UTF_8));
        python(sh, "REFUSE", "REFUSE");

        // Committed records swapped between hours.
        String sw = captureFull("swapped-records", 3);
        Path r1 = record(sw, h1, ".committed"), r2 = record(sw, h2, ".committed");
        byte[] one = Files.readAllBytes(r1);
        Files.write(r1, Files.readAllBytes(r2));
        Files.write(r2, one);
        python(sw, "REFUSE", "REFUSE");

        // Unknown record planted in the retained store.
        String ex = captureFull("extra-record", 2);
        Files.write(store(ex).resolve(key(h3 + 5 * HOUR) + ".committed"), "1 x y z\n".getBytes(StandardCharsets.UTF_8));
        python(ex, "REFUSE", "REFUSE");

        // Foreign file and an out-of-range record planted in the retained store.
        String ff = captureFull("foreign-store-file", 2);
        Files.write(store(ff).resolve("notes.txt"), "foreign".getBytes(StandardCharsets.UTF_8));
        python(ff, "REFUSE", "REFUSE");
        String oor = captureFull("out-of-range-record", 2);
        Files.write(store(oor).resolve(key(ms(FE)) + ".committed"), "1 x y z\n".getBytes(StandardCharsets.UTF_8));
        python(oor, "REFUSE", "REFUSE");

        // request.txt edited in the artifact store only (approval digest replaced); store intact.
        String rq = captureFull("request-edited", 2);
        Path request = dir(rq).resolve("request.txt");
        String text = new String(Files.readAllBytes(request), StandardCharsets.UTF_8);
        String edited = text.replaceAll("approval_sha256=[0-9a-f]{64}", "approval_sha256=" + "0".repeat(64));
        check("SETUP request-edited changed request bytes", !edited.equals(text));
        Files.write(request, edited.getBytes(StandardCharsets.UTF_8));
        python(rq, "REFUSE", "REFUSE");

        Files.write(out.resolve("expect.tsv"), expectations.toString().getBytes(StandardCharsets.UTF_8));
        System.out.println("TAMPER phase prepared " + expectations.toString().split("\n").length + " Python cross-check folders");
    }

    // ------------------------------------------------------------------ phase 2: restart every tampered export

    static void refused(String name, String folder, String stage) throws Exception {
        Map<String, String> before = bytes(dir(folder), store(folder));
        Result r = stage.equals("Full") ? full(folder, 50) : pilot(folder);
        expect(name, r, 0, false);
        check(name + " leaves every surviving byte unchanged", before.equals(bytes(dir(folder), store(folder))));
    }

    static void resume() throws Exception {
        long h3 = ms(FS) + 2 * HOUR;
        Result control = full("control", 1);
        expect("R-control resumes at the fourth hour", control, 1, true);
        check("R-control requested only the next uncommitted hour", control.calls.equals(List.of(h3 + HOUR)));

        refused("R-tail-1 final committed hour deleted", "tail-1", "Full");
        refused("R-tail-2 two trailing committed hours deleted", "tail-2", "Full");
        refused("R-tail-all every committed hour deleted", "tail-all", "Full");
        refused("R-pilot-receipts completed Pilot, all receipts deleted", "pilot-receipts", "Pilot");
        refused("R-pilot-folder completed Pilot, export folder deleted", "pilot-folder", "Pilot");
        check("R-pilot-folder no export folder was recreated", !Files.exists(dir("pilot-folder").resolve("request.txt")));
        refused("R-pilot-store completed Pilot, retained store deleted", "pilot-store", "Pilot");
        check("R-pilot-store store was not silently re-initialized", !Files.exists(store("pilot-store")));
        refused("R-pilot-scope retained scope deleted", "pilot-scope", "Pilot");
        refused("R-pilot-store-request retained store and request deleted", "pilot-store-request", "Pilot");
        check("R-pilot-store-request store was not re-initialized from receipts", !Files.exists(store("pilot-store-request")));

        Map<String, String> before = bytes(dir("committed-last"));
        Result redo = full("committed-last", 1);
        expect("R-committed-last exact prepared receipt completes commitment without a request", redo, 1, true);
        check("R-committed-last next request is the fourth hour, not a reacquisition",
                redo.calls.equals(List.of(h3 + HOUR)));
        Map<String, String> after = bytes(dir("committed-last"));
        after.keySet().retainAll(before.keySet());
        check("R-committed-last committed artifacts unchanged", before.equals(after));
        check("R-committed-last record restored", Files.exists(record("committed-last", h3, ".committed")));

        refused("R-committed-prepared-last final retained records deleted", "committed-prepared-last", "Full");
        refused("R-prepared-last final retained intent deleted", "prepared-last", "Full");
        refused("R-committed-prepared-middle middle retained records deleted", "committed-prepared-middle", "Full");
        refused("R-stale-store earlier store generation restored", "stale-store", "Full");
        refused("R-stale-artifacts earlier artifact generation restored", "stale-artifacts", "Full");

        Result both = full("rollback-both", 1);
        System.out.println("OBSERVED R-rollback-both coordinated rollback of artifacts AND retained store: calls="
                + both.calls.size() + " status=" + both.status
                + " (undetectable by design; documented residual limitation, not a single-store defect)");

        refused("R-rewrite-receipt receipt/seal/CSV rewritten with recomputed checksums", "rewrite-receipt", "Full");
        refused("R-substituted-head substituted chain head", "substituted-head", "Full");
        refused("R-swapped-records committed records swapped", "swapped-records", "Full");
        refused("R-extra-record unknown retained record", "extra-record", "Full");
        refused("R-foreign-store-file foreign file in retained store", "foreign-store-file", "Full");
        refused("R-out-of-range-record record outside the request window", "out-of-range-record", "Full");
        refused("R-request-edited request bytes differ from retained scope", "request-edited", "Full");
    }

    // ------------------------------------------------------------------ phase 3: publication cuts

    /** Property format: point#occurrence#nonce. The instrumented exporter throws AssertionError(point). */
    static boolean cut(String folder, String point, int occurrence, int budget) throws Exception {
        System.setProperty("iqa.cut", point + "#" + occurrence + "#" + folder);
        try {
            full(folder, budget);
            return false;
        } catch (AssertionError expected) {
            if (!point.equals(expected.getMessage())) throw expected;
            return true;
        } finally {
            System.clearProperty("iqa.cut");
        }
    }

    static void cuts(String[] points) throws Exception {
        long h1 = ms(FS), h2 = h1 + HOUR, h3 = h2 + HOUR;
        for (String name : points) {
            if (name.equals("reseal") || name.equals("recommit")) {
                recoveryCuts(name);
                continue;
            }
            boolean once = name.equals("scope") || name.equals("session") || name.equals("request");
            for (String timing : new String[]{"before", "after"}) {
                String point = name + "-" + timing;
                // (a) legitimate recovery after the cut
                String legit = "cut-" + point;
                approve(legit, "Full", FS, FE);
                if (!once) expect("SETUP " + legit, full(legit, 2), 2, true);
                check("CUT " + point + " fired", cut(legit, point, 1, 5));
                Map<String, String> committedBefore = committedBytes(legit);
                Result recover = full(legit, 1);
                boolean ok = recover.ok && recover.calls.size() == 1;
                check("CUT " + point + " recovery accepted with one request (calls=" + recover.calls.size()
                        + ", status=" + recover.status + ")", ok);
                if (!once) {
                    // Once the exact final receipt is retained as an intent, the hour must be completed, not re-requested.
                    boolean intent = !(name.equals("inprogress") || point.equals("prepared-before"));
                    long next = intent ? h3 + HOUR : h3;
                    check("CUT " + point + " first request after recovery is " + (intent ? "the next hour" : "the cut hour"),
                            recover.calls.equals(List.of(next)));
                }
                Map<String, String> committedAfter = committedBytes(legit);
                committedAfter.keySet().retainAll(committedBefore.keySet());
                check("CUT " + point + " previously committed bytes unchanged", committedBefore.equals(committedAfter));
                Result idempotent = full(legit, 0);
                check("CUT " + point + " restart idempotent (calls=" + idempotent.calls.size() + ")",
                        idempotent.ok && idempotent.calls.isEmpty());
                python(legit, "ACCEPT", "ACCEPT");

                if (once) continue;
                // (b) earlier committed CSV deleted while the interrupted publication is pending
                String lost = "cutloss-" + point;
                approve(lost, "Full", FS, FE);
                expect("SETUP " + lost, full(lost, 2), 2, true);
                check("CUT " + point + " fired (loss)", cut(lost, point, 1, 5));
                Files.delete(hour(lost, h1, ".csv"));
                refused("CUT " + point + " + first committed CSV deleted", lost, "Full");
                python(lost, "REFUSE", "REFUSE");

                // (c) final committed hour deleted while the interrupted publication is pending
                String tail = "cuttail-" + point;
                approve(tail, "Full", FS, FE);
                expect("SETUP " + tail, full(tail, 2), 2, true);
                check("CUT " + point + " fired (tail)", cut(tail, point, 1, 5));
                dropArtifacts(tail, h2);
                refused("CUT " + point + " + last committed hour deleted", tail, "Full");
                python(tail, "REFUSE", "REFUSE");

                // (d) the interrupted hour's own payload lost after its final receipt was retained as an intent
                boolean intent = !(name.equals("inprogress") || point.equals("prepared-before"));
                if (intent && !point.startsWith("committed-after")) {
                    String payload = "cutpayload-" + point;
                    approve(payload, "Full", FS, FE);
                    expect("SETUP " + payload, full(payload, 2), 2, true);
                    check("CUT " + point + " fired (payload)", cut(payload, point, 1, 5));
                    Path part = hour(payload, h3, ".csv.part"), csv3 = hour(payload, h3, ".csv");
                    Files.delete(Files.exists(csv3) ? csv3 : part);
                    refused("CUT " + point + " + interrupted hour payload deleted", payload, "Full");
                    python(payload, "REFUSE", "REFUSE");
                }
            }
        }
        Files.write(out.resolve("expect-cuts.tsv"), expectations.toString().getBytes(StandardCharsets.UTF_8));
    }

    /** A second interruption inside recovery itself, then a final recovery. */
    static void recoveryCuts(String name) throws Exception {
        long h4 = ms(FS) + 3 * HOUR;
        String first = name.equals("reseal") ? "prepared-after" : "receipt-before";
        for (String timing : new String[]{"before", "after"}) {
            String point = name + "-" + timing;
            String folder = "dcut-" + point;
            approve(folder, "Full", FS, FE);
            expect("SETUP " + folder, full(folder, 2), 2, true);
            check("CUT " + first + " fired before " + point, cut(folder, first, 1, 5));
            check("CUT " + point + " fired during recovery", cut(folder, point, 1, 5));
            Result recover = full(folder, 1);
            check("CUT " + point + " second recovery completes the hour without reacquisition (calls="
                    + recover.calls + ", status=" + recover.status + ")", recover.ok && recover.calls.equals(List.of(h4)));
            Result idempotent = full(folder, 0);
            check("CUT " + point + " restart idempotent", idempotent.ok && idempotent.calls.isEmpty());
            python(folder, "ACCEPT", "ACCEPT");
        }
    }

    static Map<String, String> committedBytes(String folder) throws IOException {
        Map<String, String> all = bytes(dir(folder), store(folder));
        Map<String, String> kept = new TreeMap<>();
        for (Map.Entry<String, String> e : all.entrySet()) {
            String name = e.getKey();
            if (name.contains(key(ms(FS))) || name.contains(key(ms(FS) + HOUR)) || name.endsWith("scope")
                    || name.endsWith("request.txt") || name.endsWith("session.txt")) kept.put(name, e.getValue());
        }
        return kept;
    }

    static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }
}
