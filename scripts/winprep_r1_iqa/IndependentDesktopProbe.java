import com.dukascopy.api.IConsole;
import com.dukascopy.api.IContext;
import com.dukascopy.api.IHistory;
import com.dukascopy.api.ITick;
import com.dukascopy.api.Instrument;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Stream;

/**
 * Independent R1 re-audit probe for the JForex desktop exporter.
 * Synthetic mocked history only: no JForex client, session, account or market data.
 * Usage: java -cp API_JAR:CLASSES IndependentDesktopProbe EMPTY_TEMP_DIR
 * Prints one line per case: CASE id | expected | actual calls | console status | PASS/FAIL or OBSERVED.
 */
public class IndependentDesktopProbe {
    static final String PILOT = "ACQUIRE-BOUNDED-PILOT";
    static final String FULL = "ACQUIRE-2020-01-TO-2026-11";
    static final String SESSION = "0b8f6f3e-3c1e-4c55-9a0b-6f1d2c3b4a59";
    static final String OTHER_SESSION = "7d1f2a43-90b1-4c7e-8d0a-1b2c3d4e5f60";
    static final String S = "2020-01-15T14:00:00Z";
    static final String E = "2020-01-15T15:00:00Z";
    static int failures = 0;

    public static void main(String[] args) throws Exception {
        Path base = Paths.get(args[0]).toAbsolutePath();
        Files.createDirectories(base);
        Path root = Files.createDirectories(base.resolve("files")).toRealPath();
        Path approvals = Files.createDirectories(base.resolve("approvals")).toRealPath();

        if (args.length > 1) {
            publicationCuts(root, approvals, java.util.Arrays.copyOfRange(args, 1, args.length));
            if (failures != 0) System.exit(1);
            return;
        }

        // ---- IQA-01 / IQA-02 : authorization and settings binding -------------------------
        Run pilot = run(root, approvals, "a-extended", "Pilot", S, "2020-01-15T16:00:00Z", PILOT, 1);
        expect("A1 Pilot extended to 2h with self-consistent Pilot approval", pilot, 0, false);
        expect("A2 Pilot widened to full target, Pilot token", run(root, approvals, "a-full-pilot", "Pilot",
                "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z", PILOT, 1), 0, false);
        expect("A3 Full stage full target with Pilot token", run(root, approvals, "a-full-wrongtoken", "Full",
                "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z", PILOT, 1), 0, false);
        expect("A4 Full stage arbitrary 3-month range with Full token", run(root, approvals, "a-quarter", "Full",
                "2020-01-01T00:00:00Z", "2020-04-01T00:00:00Z", FULL, 1), 0, false);
        expect("A5 Full stage mid-month month-length range", run(root, approvals, "a-midmonth", "Full",
                "2020-01-15T00:00:00Z", "2020-02-15T00:00:00Z", FULL, 1), 0, false);
        expect("A6 Stage name case variant", run(root, approvals, "a-case", "pilot", S, E, PILOT, 1), 0, false);
        Run modified = new Run(root, approvals, "a-modified", "Pilot", S, E, PILOT, 1);
        modified.writeApproval();
        modified.exporter.endUtc = "2020-01-15T15:05:00Z";   // settings edited after the approval was written
        expect("A7 Settings modified after approval", modified.execute(), 0, false);
        Run session = new Run(root, approvals, "a-session", "Pilot", S, E, PILOT, 1);
        session.writeApproval();
        session.exporter.sessionId = OTHER_SESSION;
        expect("A8 Session differs from approval", session.execute(), 0, false);
        Run dest = new Run(root, approvals, "a-dest", "Pilot", S, E, PILOT, 1);
        dest.writeApproval();
        dest.exporter.folder = "a-dest-substitute";
        expect("A9 Destination folder substituted after approval", dest.execute(), 0, false);
        Run otherRoot = new Run(root, approvals, "a-root", "Pilot", S, E, PILOT, 1);
        otherRoot.approvalRoot = "/elsewhere/files";
        otherRoot.writeApproval();
        expect("A10 Approval bound to a different strategy-files root", otherRoot.execute(), 0, false);
        Run live = new Run(root, approvals, "a-live", "Pilot", S, E, PILOT, 1);
        live.exporter.environment = "LIVE";
        live.writeApproval();
        expect("A11 LIVE environment with otherwise valid approval", live.execute(), 0, false);
        Run inside = new Run(root, approvals, "a-inside", "Pilot", S, E, PILOT, 1);
        inside.approvalPath = root.resolve("a-inside").resolve("a.approval");
        Files.createDirectories(inside.approvalPath.getParent());
        inside.writeApproval();
        expect("A12 Approval file stored inside output folder", inside.execute(), 0, false);
        Run relative = new Run(root, approvals, "a-relative", "Pilot", S, E, PILOT, 1);
        relative.writeApproval();
        relative.exporter.approvalFile = "a-relative.approval";
        expect("A13 Relative approval path", relative.execute(), 0, false);
        Run link = new Run(root, approvals, "a-link", "Pilot", S, E, PILOT, 1);
        link.writeApproval();
        Path symlink = approvals.resolve("a-link-symlink.approval");
        Files.createSymbolicLink(symlink, link.approvalPath);
        link.exporter.approvalFile = symlink.toString();
        expect("A14 Symlinked approval file", link.execute(), 0, false);
        Run trailing = new Run(root, approvals, "a-trailing", "Pilot", S, E, PILOT, 1);
        trailing.extra = "\n";
        trailing.writeApproval();
        expect("A15 Approval with trailing bytes", trailing.execute(), 0, false);
        Run month = run(root, approvals, "a-month-control", "Full", "2020-02-01T00:00:00Z", "2020-03-01T00:00:00Z", FULL, 1);
        expect("A16 CONTROL Full stage single calendar month with Full token", month, 1, true);
        Run pilotOk = run(root, approvals, "a-pilot-control", "Pilot", S, E, PILOT, 1);
        expect("A17 CONTROL exact Pilot window", pilotOk, 1, true);
        Run reuse = new Run(root, approvals, "a-pilot-control", "Pilot", S, E, PILOT, 1);
        reuse.exporter.sessionId = OTHER_SESSION;
        reuse.approvalPath = approvals.resolve("a-pilot-control-reuse.approval");
        reuse.writeApproval();
        expect("A18 Completed folder re-run under a new session/approval", reuse.execute(), 0, false);
        Run idempotent = new Run(root, approvals, "a-pilot-control", "Pilot", S, E, PILOT, 1);
        expect("A19 Restart of completed folder is idempotent (no new request)", idempotent.execute(), 0, true);

        // ---- IQA-03 : orphans, collisions and seals -----------------------------------------
        long lo = Instant.parse(S).toEpochMilli();
        long hi = Instant.parse(E).toEpochMilli();
        String key = String.format("%013d_%013d", lo, hi);
        orphan(root, approvals, "o-unknown-csv", String.format("%013d_%013d", hi, hi + 3_600_000L) + ".csv", "foreign");
        orphan(root, approvals, "o-unjournaled-csv", key + ".csv", "unjournaled");
        orphan(root, approvals, "o-seal-only", key + ".sealed", lo + "," + hi + ",1,1,1,1,00,OBSERVED,0,0,0\n");
        orphan(root, approvals, "o-random-receipt", "0000000000001_0000000000002.receipt", "x");

        Run tamper = run(root, approvals, "o-tamper", "Pilot", S, E, PILOT, 1);
        expect("O5 CONTROL capture for tamper case", tamper, 1, true);
        Path csv = root.resolve("o-tamper").resolve(key + ".csv");
        Files.write(csv, "tampered".getBytes(StandardCharsets.UTF_8));
        Run again = new Run(root, approvals, "o-tamper", "Pilot", S, E, PILOT, 1);
        expect("O6 Sealed CSV tampered, restart", again.execute(), 0, false);
        check("O6b tampered CSV bytes preserved", read(csv).equals("tampered"));

        Run crossed = run(root, approvals, "o-seal-mismatch", "Pilot", S, E, PILOT, 1);
        Path seal = root.resolve("o-seal-mismatch").resolve(key + ".sealed");
        String sealed = read(seal);
        Files.write(seal, sealed.replace("OBSERVED", "EMPTY_UNCLASSIFIED").getBytes(StandardCharsets.UTF_8));
        expect("O7 Seal disagrees with final receipt", new Run(root, approvals, "o-seal-mismatch", "Pilot", S, E, PILOT, 1).execute(), 0, false);

        // Symlinked interruption archive while an uncommitted staging file is present.
        Run arch = new Run(root, approvals, "o-archive-link", "Pilot", S, E, PILOT, 1);
        arch.mode = "interrupt";
        arch.writeApproval();
        arch.execute();
        Path dir = root.resolve("o-archive-link");
        Files.write(dir.resolve(key + ".csv.part"), "staged".getBytes(StandardCharsets.UTF_8));
        Path outside = Files.createDirectories(base.resolve("outside-archive"));
        Path archive = dir.resolve("interrupted");
        if (Files.exists(archive)) {
            try (Stream<Path> old = Files.list(archive)) {
                for (Path p : (Iterable<Path>) old::iterator) Files.move(p, outside.resolve("pre-" + p.getFileName()));
            }
            Files.delete(archive);
        }
        Files.createSymbolicLink(archive, outside);
        Run archRun = new Run(root, approvals, "o-archive-link", "Pilot", S, E, PILOT, 1);
        Result r = archRun.execute();
        boolean leaked;
        try (Stream<Path> files = Files.list(outside)) {
            leaked = files.anyMatch(p -> p.getFileName().toString().startsWith(key));
        }
        observe("O8 Symlinked 'interrupted' archive: history calls=" + r.calls + ", staging moved through link=" + leaked
                + ", status=" + r.status);

        check("O8 Refusal preserves staging and leaves link target untouched",
                !leaked && r.calls == 0 && r.error
                        && Files.readString(dir.resolve(key + ".csv.part")).equals("staged"));

        // ---- IQA-04 : receipt prefix and tail truncation ------------------------------------
        Run two = new Run(root, approvals, "c-month", "Full", "2020-02-01T00:00:00Z", "2020-03-01T00:00:00Z", FULL, 2);
        two.writeApproval();
        expect("C1 CONTROL Full month, two hourly chunks then stop", two.execute(), 2, true);
        long m0 = Instant.parse("2020-02-01T00:00:00Z").toEpochMilli();
        String k1 = String.format("%013d_%013d", m0, m0 + 3_600_000L);
        String k2 = String.format("%013d_%013d", m0 + 3_600_000L, m0 + 7_200_000L);
        Path cm = root.resolve("c-month");
        for (String suffix : new String[]{".csv", ".receipt", ".sealed"}) Files.delete(cm.resolve(k1 + suffix));
        expect("C2 Earlier hour removed while later hour remains", new Run(root, approvals, "c-month", "Full",
                "2020-02-01T00:00:00Z", "2020-03-01T00:00:00Z", FULL, 2).execute(), 0, false);
        Run two2 = new Run(root, approvals, "c-tail", "Full", "2020-03-01T00:00:00Z", "2020-04-01T00:00:00Z", FULL, 2);
        two2.writeApproval();
        expect("C3 CONTROL capture before tail truncation", two2.execute(), 2, true);
        long t0 = Instant.parse("2020-03-01T00:00:00Z").toEpochMilli();
        String t2 = String.format("%013d_%013d", t0 + 3_600_000L, t0 + 7_200_000L);
        Path ct = root.resolve("c-tail");
        for (String suffix : new String[]{".csv", ".receipt", ".sealed"}) Files.delete(ct.resolve(t2 + suffix));
        Result tail = new Run(root, approvals, "c-tail", "Full", "2020-03-01T00:00:00Z", "2020-04-01T00:00:00Z", FULL, 1).execute();
        observe("C3 NEW-01 final hour removed (receipt+seal+csv): restart history calls=" + tail.calls
                + " (0 would mean detected), status=" + tail.status);

        expect("C3 Missing committed tail refuses restart", tail, 0, false);

        System.out.println(failures == 0 ? "INDEPENDENT-JF: all expectations met" : "INDEPENDENT-JF: " + failures + " FAILED");
        if (failures != 0) System.exit(1);
    }

    static void publicationCuts(Path root, Path approvals, String[] points) throws Exception {
        for (String name : points) {
            for (String timing : new String[]{"before", "after"}) {
                String point = name + "-" + timing;
                Run run = new Run(root, approvals, point, "Pilot", S, E, PILOT, 1);
                run.writeApproval();
                System.setProperty("hdr2.cut", point);
                try {
                    run.execute();
                    throw new IllegalStateException("Cut did not execute: " + point);
                } catch (AssertionError cut) {
                    if (!point.equals(cut.getMessage())) throw cut;
                } finally {
                    System.clearProperty("hdr2.cut");
                }
                boolean publishedIntent = !(name.equals("scope") || name.equals("session")
                        || name.equals("request") || point.equals("prepared-before"));
                expect("Recovery " + point, run.execute(), publishedIntent ? 0 : 1, true);
                expect("Idempotent " + point, run.execute(), 0, true);
            }
        }
    }

    static void orphan(Path root, Path approvals, String folder, String name, String body) throws Exception {
        Run first = new Run(root, approvals, folder, "Pilot", S, E, PILOT, 1);
        first.mode = "interrupt";
        first.writeApproval();
        first.execute();
        Path file = root.resolve(folder).resolve(name);
        Files.write(file, body.getBytes(StandardCharsets.UTF_8));
        Map<String, String> before = snapshot(root.resolve(folder));
        Result r = new Run(root, approvals, folder, "Pilot", S, E, PILOT, 1).execute();
        expect("O " + folder + " unrecognized artifact '" + name + "'", r, 0, false);
        check("O " + folder + " all bytes preserved", before.equals(snapshot(root.resolve(folder))));
    }

    static Map<String, String> snapshot(Path dir) throws Exception {
        Map<String, String> out = new TreeMap<>();
        try (Stream<Path> files = Files.walk(dir)) {
            for (Path p : (Iterable<Path>) files::iterator) {
                if (Files.isRegularFile(p) && !p.getFileName().toString().equals(".capture.lock")) {
                    out.put(dir.relativize(p).toString(), read(p));
                }
            }
        }
        return out;
    }

    static Run run(Path root, Path approvals, String folder, String stage, String start, String end,
                   String token, int stopAfter) throws Exception {
        Run run = new Run(root, approvals, folder, stage, start, end, token, stopAfter);
        run.writeApproval();
        run.result = run.execute();
        return run;
    }

    static void expect(String name, Run run, int calls, boolean ok) {
        expect(name, run.result, calls, ok);
    }

    static void expect(String name, Result result, int calls, boolean ok) {
        boolean pass = result.calls == calls && (ok == !result.error);
        if (!pass) failures++;
        System.out.println("CASE " + name + " | expected calls=" + calls + (ok ? " accepted" : " refused")
                + " | actual calls=" + result.calls + " status=" + result.status + " | " + (pass ? "PASS" : "FAIL"));
    }

    static void check(String name, boolean condition) {
        if (!condition) failures++;
        System.out.println("CHECK " + name + " | " + (condition ? "PASS" : "FAIL"));
    }

    static void observe(String text) {
        System.out.println("OBSERVED " + text);
    }

    static String read(Path p) throws Exception {
        return new String(Files.readAllBytes(p), StandardCharsets.UTF_8);
    }

    static final class Result {
        int calls;
        String status;
        boolean error;
    }

    static final class Run {
        final JForexHistoryExport exporter = new JForexHistoryExport();
        final Path root;
        final String token;
        final int stopAfter;
        Path approvalPath;
        String approvalRoot;
        String extra = "";
        String mode = "normal";
        Result result;

        Run(Path root, Path approvals, String folder, String stage, String start, String end, String token, int stopAfter) {
            this.root = root;
            this.token = token;
            this.stopAfter = stopAfter;
            exporter.startUtc = start;
            exporter.endUtc = end;
            exporter.folder = folder;
            exporter.environment = "DEMO";
            exporter.clientBuild = "4.1.0";
            exporter.apiVersion = "2.13.99";
            exporter.sessionId = SESSION;
            exporter.stage = stage;
            approvalPath = approvals.resolve(folder + ".approval");
            approvalRoot = root.toString();
            exporter.approvalFile = approvalPath.toString();
        }

        void writeApproval() throws Exception {
            Instant lo = Instant.parse(exporter.startUtc);
            Instant hi = Instant.parse(exporter.endUtc);
            String body = "schema=1\nsource=JForex\nsymbol=XAU/USD\nenvironment=DEMO\nstage=" + exporter.stage
                    + "\napproval=" + token + "\nroot=" + approvalRoot + "\nfolder=" + exporter.folder
                    + "\nstart_epoch_ms=" + lo.toEpochMilli() + "\nend_epoch_ms=" + hi.toEpochMilli()
                    + "\nchunk_ms=3600000\nsession_id=" + exporter.sessionId + "\nclient_build=" + exporter.clientBuild
                    + "\napi_version=" + exporter.apiVersion + "\n" + extra;
            Files.write(approvalPath, body.getBytes(StandardCharsets.UTF_8));
            exporter.approvalFile = approvalPath.toString();
        }

        Result execute() throws Exception {
            Result out = new Result();
            List<Long> calls = new ArrayList<>();
            IHistory history = proxy(IHistory.class, (obj, method, args) -> {
                if (!method.getName().equals("getTicks")) throw new AssertionError("Unexpected history API " + method);
                calls.add((Long) args[1]);
                if (mode.equals("interrupt")) throw new Interrupted();
                long time = (Long) args[1];
                return Collections.singletonList(proxy(ITick.class, (t, f, ignored) -> {
                    switch (f.getName()) {
                        case "getTime": return time;
                        case "getBid": return 2000.0;
                        case "getAsk": return 2000.5;
                        case "getBidVolume": return 1.0;
                        case "getAskVolume": return 1.0;
                        default: throw new AssertionError(f.getName());
                    }
                }));
            });
            ByteArrayOutputStream log = new ByteArrayOutputStream();
            PrintStream stream = new PrintStream(log, true, "UTF-8");
            IConsole console = proxy(IConsole.class, (obj, method, args) -> stream);
            IContext context = proxy(IContext.class, (obj, method, args) -> {
                switch (method.getName()) {
                    case "getSubscribedInstruments": return Collections.singleton(Instrument.XAUUSD);
                    case "getFilesDir": return root.toFile();
                    case "getConsole": return console;
                    case "getHistory": return history;
                    case "isStopped": return calls.size() >= stopAfter;
                    case "stop": return null;
                    default: throw new AssertionError(method.getName());
                }
            });
            try {
                exporter.onStart(context);
            } catch (Interrupted expected) {
                // Simulated process death inside the history request.
            }
            out.calls = calls.size();
            String text = log.toString("UTF-8").trim();
            out.status = text.isEmpty() ? "-" : text.split("\n")[0].replaceAll(" \\|.*", "").replaceAll("HDR2 private folder .*", "OK");
            out.error = !text.startsWith("HDR2 private folder");
            return out;
        }
    }

    static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }

    static final class Interrupted extends Error {}
}
