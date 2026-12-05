import com.dukascopy.api.Configurable;
import com.dukascopy.api.IAccount;
import com.dukascopy.api.IBar;
import com.dukascopy.api.IContext;
import com.dukascopy.api.IMessage;
import com.dukascopy.api.IStrategy;
import com.dukascopy.api.ITick;
import com.dukascopy.api.Instrument;
import com.dukascopy.api.JFException;
import com.dukascopy.api.Period;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStream;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.HashSet;
import java.util.Set;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

/** Standalone local JForex strategy for historical quote export. */
public class JForexHistoryExport implements IStrategy {
    private static final long HOUR_MS = 3_600_000L;
    private static final Instant TARGET_START = Instant.parse("2020-01-01T00:00:00Z");
    private static final Instant TARGET_END = Instant.parse("2026-12-01T00:00:00Z");

    @Configurable("Start UTC")
    public String startUtc = "2026-11-30T14:00:00Z";
    @Configurable("End UTC (exclusive)")
    public String endUtc = "2026-11-30T15:00:00Z";
    @Configurable("Output folder name within strategy files")
    public String folder = "hdr2-xauusd-pilot";

    @Configurable("Owner-attested environment (DEMO or LIVE)")
    public String environment = "";
    @Configurable("JForex client build from About")
    public String clientBuild = "";
    @Configurable("JForex API version from the client")
    public String apiVersion = "";
    @Configurable("Random capture session UUID (same session on resume)")
    public String sessionId = "";

    @Configurable("Approved stage (Probe, Pilot or Full)")
    public String stage = "";
    @Configurable("Absolute path to private launcher approval file")
    public String approvalFile = "";

    @Override
    public void onStart(IContext context) throws JFException {
        try {
            Instant start = Instant.parse(startUtc);
            Instant end = Instant.parse(endUtc);
            if (start.isBefore(TARGET_START) || end.isAfter(TARGET_END) || !start.isBefore(end)
                    || start.getEpochSecond() % 60 != 0 || end.getEpochSecond() % 60 != 0
                    || start.getNano() != 0 || end.getNano() != 0
                    || !folder.matches("[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}")) {
                throw new IllegalArgumentException("Invalid UTC window or folder");
            }
            Path root = context.getFilesDir().toPath().toRealPath();
            String approvalDigest = verifyApproval(root, start, end);
            if (!context.getSubscribedInstruments().contains(Instrument.XAUUSD)) {
                throw new IllegalArgumentException("Subscribe to XAU/USD in the terminal");
            }
            String session = sessionManifest();
            Path directory = root.resolve(folder);
            if (Files.exists(directory, LinkOption.NOFOLLOW_LINKS)) {
                if (Files.isSymbolicLink(directory) || !Files.isDirectory(directory)) {
                    throw new IOException("OUTPUT_COLLISION");
                }
            } else {
                Files.createDirectory(directory);
            }
            if (Files.isSymbolicLink(directory.resolve(".capture.lock"))) throw new IOException("OUTPUT_COLLISION");
            try (FileChannel channel = FileChannel.open(directory.resolve(".capture.lock"),
                    StandardOpenOption.CREATE, StandardOpenOption.WRITE);
                 FileLock lock = channel.tryLock()) {
                if (lock == null) throw new IOException("Output folder is already locked");
                bindPlan(directory, start, end, session, approvalDigest);
                verifyDirectory(directory, start.toEpochMilli(), end.toEpochMilli());
                long observed = 0;
                long empty = 0;
                long excluded = 0;
                for (long from = start.toEpochMilli(); from < end.toEpochMilli(); from += HOUR_MS) {
                    long to = Math.min(from + HOUR_MS, end.toEpochMilli());
                    if (context.isStopped()) break;
                    String status = capture(context, directory, from, to);
                    if ("OBSERVED".equals(status)) observed++;
                    else if ("EMPTY_UNCLASSIFIED".equals(status)) empty++;
                    else if ("UNEXPECTED_OUT_OF_WINDOW_ROWS".equals(status)) excluded++;
                    else {
                        context.getConsole().getErr().println(status + " at " + Instant.ofEpochMilli(from));
                        return;
                    }
                }
                context.getConsole().getOut().println("HDR2 private folder " + directory
                        + " | observed hourly chunks " + observed + " | unclassified empty chunks " + empty + " | excluded-row chunks " + excluded);
            }
        } catch (IOException error) {
            String status = error.getMessage();
            if (!"SESSION_OR_REQUEST_MISMATCH".equals(status) && !"SESSION_MANIFEST_MISSING".equals(status)
                    && !"RECEIPT_MISMATCH".equals(status) && !"RAW_FINGERPRINT_MISMATCH".equals(status)
                    && !"RECEIPT_STATE_INVALID".equals(status) && !"AUTHORIZATION_REQUIRED".equals(status)
                    && !"OUTPUT_COLLISION".equals(status)) status = "LOCAL_IO_FAILURE";
            context.getConsole().getErr().println(status);
        } catch (NoSuchAlgorithmException | RuntimeException error) {
            context.getConsole().getErr().println("HDR2 capture stopped (" + error.getClass().getSimpleName() + ")");
        } finally {
            context.stop();
        }
    }

    private String verifyApproval(Path root, Instant start, Instant end)
            throws IOException, NoSuchAlgorithmException {
        if (approvalFile.isEmpty()) throw new IOException("AUTHORIZATION_REQUIRED");
        Path path = Paths.get(approvalFile);
        String token;
        if ("Full".equals(stage)) {
            boolean full = start.equals(TARGET_START) && end.equals(TARGET_END);
            boolean month = start.equals(start.truncatedTo(ChronoUnit.DAYS))
                    && start.atOffset(ZoneOffset.UTC).getDayOfMonth() == 1
                    && end.equals(start.atOffset(ZoneOffset.UTC).plusMonths(1).toInstant());
            if (!full && !month) throw new IOException("AUTHORIZATION_REQUIRED");
            token = "ACQUIRE-2020-01-TO-2026-11";
        } else if ("Probe".equals(stage) || "Pilot".equals(stage)) {
            String day = start.toString().substring(0, 10);
            if (!(day.equals("2020-01-15") || day.equals("2020-03-09") || day.equals("2023-03-13")
                    || day.equals("2026-03-09") || day.equals("2026-11-30"))
                    || !start.equals(Instant.parse(day + "T14:00:00Z"))
                    || !end.equals(start.plusSeconds("Probe".equals(stage) ? 300 : 3600))) {
                throw new IOException("AUTHORIZATION_REQUIRED");
            }
            token = "Probe".equals(stage) ? "ACQUIRE-HISTORICAL-PROBE" : "ACQUIRE-BOUNDED-PILOT";
        } else {
            throw new IOException("AUTHORIZATION_REQUIRED");
        }
        String expected = "schema=1\nsource=JForex\nsymbol=XAU/USD\nenvironment=DEMO\nstage=" + stage
                + "\napproval=" + token + "\nroot=" + root + "\nfolder=" + folder
                + "\nstart_epoch_ms=" + start.toEpochMilli() + "\nend_epoch_ms=" + end.toEpochMilli()
                + "\nchunk_ms=" + HOUR_MS + "\nsession_id=" + sessionId + "\nclient_build=" + clientBuild
                + "\napi_version=" + apiVersion + "\n";
        if (!"DEMO".equals(environment) || !"2.13.99".equals(apiVersion) || !path.isAbsolute()
                || path.normalize().startsWith(root.resolve(folder)) || Files.isSymbolicLink(path)
                || !Files.isRegularFile(path) || !expected.equals(read(path))) {
            throw new IOException("AUTHORIZATION_REQUIRED");
        }
        return hex(MessageDigest.getInstance("SHA-256").digest(expected.getBytes(StandardCharsets.UTF_8)));
    }

    private static void verifyDirectory(Path directory, long start, long end)
            throws IOException, NoSuchAlgorithmException {
        Set<String> allowed = new HashSet<>();
        boolean unfinished = false;
        for (long from = start; from < end; from += HOUR_MS) {
            long to = Math.min(from + HOUR_MS, end);
            String key = String.format(Locale.ROOT, "%013d_%013d", from, to);
            Path marker = directory.resolve(key + ".receipt");
            Path seal = directory.resolve(key + ".sealed");
            Path csv = directory.resolve(key + ".csv");
            Path part = directory.resolve(key + ".csv.part");
            for (Path path : new Path[]{marker, seal, csv, part}) {
                if (Files.isSymbolicLink(path)) throw new IOException("OUTPUT_COLLISION");
            }
            if (unfinished && (Files.exists(marker) || Files.exists(seal) || Files.exists(csv) || Files.exists(part))) {
                throw new IOException("RECEIPT_MISMATCH");
            }
            if (Files.exists(marker)) {
                allowed.add(marker.getFileName().toString());
                String[] prior = receiptFields(marker, from, to);
                if (isFinal(prior[7]) && !Files.exists(seal)) throw new IOException("RECEIPT_MISMATCH");
                if (!isFinal(prior[7]) && !("IN_PROGRESS".equals(prior[7]) || "HISTORY_API_ERROR".equals(prior[7]))) {
                    throw new IOException("RECEIPT_STATE_INVALID");
                }
            }
            if (Files.exists(seal)) {
                if (!Files.exists(marker)) throw new IOException("RECEIPT_MISMATCH");
                String[] sealed = receiptFields(seal, from, to);
                String[] prior = receiptFields(marker, from, to);
                if (!isFinal(sealed[7]) || (isFinal(prior[7]) && !read(marker).equals(read(seal)))) {
                    throw new IOException("RECEIPT_MISMATCH");
                }
                Path payload = Files.exists(csv) ? csv : part;
                verifyRaw(payload, sealed);
                if (isFinal(prior[7]) && !Files.exists(csv)) throw new IOException("RAW_FINGERPRINT_MISMATCH");
                if (Files.exists(part)) {
                    verifyRaw(part, sealed);
                    allowed.add(part.getFileName().toString());
                }
                allowed.add(seal.getFileName().toString());
                allowed.add(csv.getFileName().toString());
            } else {
                unfinished = true;
                if (Files.exists(csv)) throw new IOException("OUTPUT_COLLISION");
                if (Files.exists(part)) {
                    if (!Files.exists(marker)) throw new IOException("OUTPUT_COLLISION");
                    allowed.add(part.getFileName().toString());
                }
            }
        }
        try (java.nio.file.DirectoryStream<Path> paths = Files.newDirectoryStream(directory)) {
            for (Path path : paths) {
                String name = path.getFileName().toString();
                if ((name.endsWith(".csv") || name.endsWith(".csv.part") || name.endsWith(".receipt")
                        || name.endsWith(".sealed")) && !allowed.contains(name)) {
                    throw new IOException("OUTPUT_COLLISION");
                }
            }
        }
    }

    private static String[] receiptFields(Path marker, long from, long to) throws IOException {
        String[] fields = read(marker).trim().split(",", -1);
        if (fields.length != 11 || Long.parseLong(fields[0]) != from || Long.parseLong(fields[1]) != to) {
            throw new IOException("RECEIPT_MISMATCH");
        }
        return fields;
    }

    private static boolean isFinal(String state) {
        return "OBSERVED".equals(state) || "UNEXPECTED_OUT_OF_WINDOW_ROWS".equals(state)
                || "EMPTY_UNCLASSIFIED".equals(state);
    }

    private static void verifyRaw(Path path, String[] row) throws IOException, NoSuchAlgorithmException {
        if (!Files.isRegularFile(path) || Long.parseLong(row[5]) != Files.size(path)
                || !row[6].equals(checksum(path))) throw new IOException("RAW_FINGERPRINT_MISMATCH");
    }

    private String sessionManifest() {
        if (!("DEMO".equals(environment) || "LIVE".equals(environment))
                || !clientBuild.matches("[0-9]{1,5}(\\.[0-9]{1,5}){1,3}")
                || !apiVersion.matches("[0-9]{1,5}(\\.[0-9]{1,5}){1,3}")
                || !sessionId.matches("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
                || UUID.fromString(sessionId).version() != 4 || UUID.fromString(sessionId).variant() != 2) {
            throw new IllegalArgumentException("Set the privacy-safe R1 session fields");
        }
        Package api = IContext.class.getPackage();
        String reportedApi = api == null ? null : api.getImplementationVersion();
        if (reportedApi != null && !reportedApi.equals(apiVersion)) {
            throw new IllegalArgumentException("API version mismatch");
        }
        String javaVersion = System.getProperty("java.version", "unknown");
        if (!javaVersion.matches("[a-zA-Z0-9._+\\-]{1,40}")) javaVersion = "unknown";
        return "schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=" + environment
                + "\nclient_build=" + clientBuild + "\napi_version=" + apiVersion + "\napi_version_origin="
                + (reportedApi == null ? "OWNER_ATTESTED" : "RUNTIME_MATCHED")
                + "\nclient_environment_origin=OWNER_ATTESTED\njava_version=" + javaVersion
                + "\nsession_id=" + sessionId + "\n";
    }

    private void bindPlan(Path directory, Instant start, Instant end, String session, String approvalDigest)
            throws IOException, NoSuchAlgorithmException {
        Path plan = directory.resolve("request.txt");
        Path manifest = directory.resolve("session.txt");
        String requested = "schema=2\nsource=JForex\nsymbol=XAU/USD\nstart=" + start + "\nend_exclusive=" + end
                + "\nchunk_ms=" + HOUR_MS + "\nstage=" + stage + "\napproval_sha256=" + approvalDigest
                + "\nsession_id=" + sessionId + "\nsession_sha256="
                + hex(MessageDigest.getInstance("SHA-256").digest(session.getBytes(StandardCharsets.UTF_8))) + "\n";
        if (Files.isSymbolicLink(plan) || Files.isSymbolicLink(manifest)) throw new IOException("OUTPUT_COLLISION");
        if (!Files.exists(plan)) {
            try (java.nio.file.DirectoryStream<Path> paths = Files.newDirectoryStream(directory)) {
                for (Path item : paths) {
                    String name = item.getFileName().toString();
                    if (!(name.equals(".capture.lock") || name.equals("session.txt") || name.equals("interrupted"))) {
                        throw new IOException("OUTPUT_COLLISION");
                    }
                }
            }
        }
        if (Files.exists(plan) && !requested.equals(read(plan))) {
            throw new IOException("SESSION_OR_REQUEST_MISMATCH");
        }
        if (Files.exists(manifest)) {
            if (!session.equals(read(manifest))) throw new IOException("SESSION_OR_REQUEST_MISMATCH");
        } else if (Files.exists(plan)) {
            throw new IOException("SESSION_MANIFEST_MISSING");
        } else {
            publish(manifest, session);
        }
        if (!Files.exists(plan)) publish(plan, requested);
    }

    private static String read(Path path) throws IOException {
        return new String(Files.readAllBytes(path), StandardCharsets.UTF_8);
    }

    private static void publish(Path file, String contents) throws IOException {
        Path archive = file.getParent().resolve("interrupted");
        if (Files.isSymbolicLink(archive)) throw new IOException("OUTPUT_COLLISION");
        Files.createDirectories(archive);
        Path temporary = Files.createTempFile(archive, file.getFileName() + ".", ".incomplete");
        Files.write(temporary, contents.getBytes(StandardCharsets.UTF_8));
        try (FileChannel channel = FileChannel.open(temporary, StandardOpenOption.WRITE)) {
            channel.force(true);
        }
        if (file.toString().endsWith(".receipt")) {
            Files.move(temporary, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } else {
            Files.move(temporary, file);
        }
    }

    private static String receipt(long from, long to, long count, String first, String last,
                                  long size, String digest, String state, long errors,
                                  long excluded, long interruptions) {
        return from + "," + to + "," + count + "," + first + "," + last + "," + size + "," + digest
                + "," + state + "," + errors + "," + excluded + "," + interruptions + "\n";
    }

    private static String capture(IContext context, Path directory, long from, long to)
            throws IOException, NoSuchAlgorithmException {
        String key = String.format(Locale.ROOT, "%013d_%013d", from, to);
        Path marker = directory.resolve(key + ".receipt");
        Path csv = directory.resolve(key + ".csv");
        Path temporary = directory.resolve(key + ".csv.part");
        Path seal = directory.resolve(key + ".sealed");
        long errors = 0;
        long interruptions = 0;
        if (Files.exists(seal)) {
            String[] sealed = receiptFields(seal, from, to);
            if (!Files.exists(csv)) Files.move(temporary, csv);
            verifyRaw(csv, sealed);
            if (!read(marker).equals(read(seal))) publish(marker, read(seal));
            return sealed[7];
        }
        if (Files.exists(marker)) {
            String[] prior = receiptFields(marker, from, to);
            errors = Long.parseLong(prior[8]);
            interruptions = Long.parseLong(prior[10]);
            if ("IN_PROGRESS".equals(prior[7])) interruptions++;
        }
        if (Files.exists(temporary)) {
            Files.move(temporary, directory.resolve("interrupted").resolve(key + "." + UUID.randomUUID() + ".incomplete"));
        }
        publish(marker, receipt(from, to, 0, "", "", 0, "", "IN_PROGRESS", errors, 0, interruptions));
        List<ITick> ticks;
        try {
            ticks = context.getHistory().getTicks(Instrument.XAUUSD, from, to - 1);
            if (ticks == null) throw new IllegalStateException("Null history response");
        } catch (JFException | RuntimeException error) {
            publish(marker, receipt(from, to, 0, "", "", 0, "", "HISTORY_API_ERROR", errors + 1, 0, interruptions));
            return "HISTORY_API_ERROR";
        }
        long count = 0;
        long excluded = 0;
        long first = Long.MAX_VALUE;
        long last = Long.MIN_VALUE;
        try (BufferedWriter writer = Files.newBufferedWriter(temporary, StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW)) {
            writer.write("epoch_ms,bid,ask,bid_volume,ask_volume\n");
            for (ITick tick : ticks) {
                long stamp = tick.getTime();
                if (stamp < from || stamp >= to) {
                    excluded++;
                    continue;
                }
                writer.write(stamp + "," + tick.getBid() + "," + tick.getAsk() + ","
                        + tick.getBidVolume() + "," + tick.getAskVolume() + "\n");
                first = Math.min(first, stamp);
                last = Math.max(last, stamp);
                count++;
            }
        }
        String status = excluded > 0 ? "UNEXPECTED_OUT_OF_WINDOW_ROWS"
                : (count == 0 ? "EMPTY_UNCLASSIFIED" : "OBSERVED");
        String row = receipt(from, to, count, count == 0 ? "" : Long.toString(first),
                count == 0 ? "" : Long.toString(last), Files.size(temporary), checksum(temporary),
                status, errors, excluded, interruptions);
        try (FileChannel channel = FileChannel.open(temporary, StandardOpenOption.WRITE)) {
            channel.force(true);
        }
        publish(seal, row);
        Files.move(temporary, csv);
        publish(marker, row);
        return status;
    }

    private static String checksum(Path file) throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
        }
        return hex(digest.digest());
    }

    private static String hex(byte[] bytes) {
        StringBuilder hex = new StringBuilder();
        for (byte value : bytes) hex.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return hex.toString();
    }

    @Override public void onStop() {}
    @Override public void onTick(Instrument instrument, ITick tick) {}
    @Override public void onBar(Instrument instrument, Period period, IBar ask, IBar bid) {}
    @Override public void onMessage(IMessage message) {}
    @Override public void onAccount(IAccount account) {}
}
