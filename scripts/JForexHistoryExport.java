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
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.SeekableByteChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.FileStore;
import java.nio.file.NoSuchFileException;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.BasicFileAttributes;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.EnumSet;
import java.util.HashSet;
import java.util.HashMap;
import java.util.Map;
import java.util.Locale;
import java.util.Set;
import java.util.List;
import java.util.UUID;
import java.util.Iterator;
import java.util.stream.Stream;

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

    @Configurable("Approved stage (Probe, Pilot, Full or Bounded)")
    public String stage = "";
    @Configurable("Absolute path to private launcher approval file")
    public String approvalFile = "";

    @Configurable("Bounded mode: owner Windows system directory")
    public String systemPath = "";
    @Configurable("Bounded mode: isolated vendor cache directory")
    public String cachePath = "";
    @Configurable("Bounded mode: full-day staging budget (decimal bytes)")
    public long stagingBytes = 0;
    @Configurable("Bounded mode: enforceable cache budget (decimal bytes)")
    public long cacheBytes = 0;
    @Configurable("Bounded mode: maximum raw bytes per hour")
    public long hourBytes = 0;

    @FunctionalInterface
    interface CapacityProbe {
        long usable(Path path, FileStore store) throws IOException;
    }

    private final CapacityProbe capacity;

    public JForexHistoryExport() {
        this((path, store) -> store.getUsableSpace());
    }

    JForexHistoryExport(CapacityProbe capacity) {
        this.capacity = capacity;
    }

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
            Path selectedRoot = context.getFilesDir().toPath().toAbsolutePath().normalize();
            Path root = selectedRoot.toRealPath();
            if (!root.equals(selectedRoot)) throw new IOException("OUTPUT_COLLISION");
            checkDirectory(root, true);
            String approvalDigest = verifyApproval(root, start, end);
            if ("Bounded".equals(stage)) checkBounded(root.resolve(folder), 0);
            if (!context.getSubscribedInstruments().contains(Instrument.XAUUSD)) {
                throw new IllegalArgumentException("Subscribe to XAU/USD in the terminal");
            }
            String session = sessionManifest();
            Path directory = root.resolve(folder);
            if (Files.exists(directory, LinkOption.NOFOLLOW_LINKS)) {
                checkDirectory(directory, true);
            } else {
                Files.createDirectory(directory);
            }
            checkDirectory(directory.resolve("interrupted"), false);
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
                long generation = 0;
                String head = checksum(commitmentDirectory(directory).resolve("scope"));
                for (long from = start.toEpochMilli(); from < end.toEpochMilli(); from += HOUR_MS) {
                    long to = Math.min(from + HOUR_MS, end.toEpochMilli());
                    if (context.isStopped()) break;
                    if ("Bounded".equals(stage) && !Files.exists(
                            commitmentDirectory(directory).resolve(windowKey(from, to) + ".committed"))) {
                        checkBounded(directory, Math.addExact(hourBytes, 65536));
                    }
                    String status = "Bounded".equals(stage)
                            ? capture(context, directory, from, to, generation + 1, head, this)
                            : capture(context, directory, from, to, generation + 1, head);
                    if ("Bounded".equals(stage)) checkBounded(directory, 0);
                    if (isFinal(status)) {
                        generation++;
                        head = checksum(commitmentDirectory(directory).resolve(windowKey(from, to) + ".committed"));
                    }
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
                    && !"BOUNDED_STORAGE_REFUSED".equals(status)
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
        } else if ("Bounded".equals(stage)) {
            if (!start.equals(start.truncatedTo(ChronoUnit.DAYS))
                    || !end.equals(start.plusSeconds(86400)) || hourBytes < 40 || cacheBytes <= 0
                    || stagingBytes < Math.addExact(Math.multiplyExact(24, Math.addExact(hourBytes, 65536)), 1048576)) {
                throw new IOException("AUTHORIZATION_REQUIRED");
            }
            token = "ACQUIRE-BOUNDED-UTC-DAY";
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
        if ("Bounded".equals(stage)) {
            expected += "system_path=" + systemPath + "\ncache_path=" + cachePath
                    + "\nstaging_bytes=" + stagingBytes + "\ncache_bytes=" + cacheBytes
                    + "\nhour_bytes=" + hourBytes + "\n";
        }
        if (!"DEMO".equals(environment) || !"2.13.99".equals(apiVersion) || !path.isAbsolute()
                || path.normalize().startsWith(root.resolve(folder)) || Files.isSymbolicLink(path)
                || !Files.isRegularFile(path) || !expected.equals(read(path))) {
            throw new IOException("AUTHORIZATION_REQUIRED");
        }
        return hex(MessageDigest.getInstance("SHA-256").digest(expected.getBytes(StandardCharsets.UTF_8)));
    }

    private void checkBounded(Path directory, long stagingGrowth) throws IOException {
        String windows = System.getenv("SystemRoot");
        if (windows == null || !Paths.get(windows).toRealPath().equals(Paths.get(systemPath).toRealPath())) {
            throw new IOException("BOUNDED_STORAGE_REFUSED");
        }
        Path cache = Paths.get(cachePath);
        if (!cache.isAbsolute() || !cache.toRealPath().equals(cache)
                || cache.startsWith(directory.getParent()) || directory.getParent().startsWith(cache)) {
            throw new IOException("BOUNDED_STORAGE_REFUSED");
        }
        long staged = treeBytes(directory.getParent());
        long cacheUsed = treeBytes(cache);
        if (Math.addExact(staged, stagingGrowth) > stagingBytes || cacheUsed > cacheBytes) {
            throw new IOException("BOUNDED_STORAGE_REFUSED");
        }
        long spareCache = stagingGrowth > 0 ? cacheBytes - cacheUsed : 0;
        Path[] paths = {directory.getParent(), cache, Paths.get(systemPath)};
        Object[] devices = new Object[paths.length];
        long[] free = new long[paths.length];
        for (int i = 0; i < paths.length; i++) {
            Path real = paths[i].toRealPath();
            FileStore store = Files.getFileStore(real);
            devices[i] = volumeIdentity(real, store);
            free[i] = capacity.usable(real, store);
        }
        admitVolumes(devices, free, new long[]{stagingGrowth, spareCache, 20_000_000_000L});
    }

    private static Object volumeIdentity(Path path, FileStore store) throws IOException {
        try {
            String os = System.getProperty("os.name", "").toLowerCase(Locale.ROOT);
            if (os.equals("linux")) {
                Object device = Files.getAttribute(path, "unix:dev");
                if (device instanceof Number) return device;
            } else if (os.startsWith("windows") && "NTFS".equalsIgnoreCase(store.type())
                    && path.getRoot() != null && path.getRoot().toString().matches("[A-Za-z]:\\\\")) {
                // NTFS volume serial follows the redirected target. A collision is grouped
                // conservatively: summed claims are checked against the smallest free reading.
                Object serial = store.getAttribute("volume:vsn");
                if (serial instanceof Integer && (Integer) serial != 0) return serial;
            }
        } catch (UnsupportedOperationException | IllegalArgumentException ex) {
            throw new IOException("BOUNDED_STORAGE_REFUSED: volume identity unavailable", ex);
        }
        throw new IOException("BOUNDED_STORAGE_REFUSED: volume identity unavailable");
    }

    private static void admitVolumes(Object[] devices, long[] free, long[] claims) throws IOException {
        Map<Object, Long> available = new HashMap<>();
        Map<Object, Long> required = new HashMap<>();
        for (int i = 0; i < devices.length; i++) {
            Object device = devices[i];
            if (device == null || free[i] < 0) {
                throw new IOException("BOUNDED_STORAGE_REFUSED: volume identity or capacity unavailable");
            }
            available.merge(device, free[i], Math::min);
            required.merge(device, claims[i], Math::addExact);
        }
        for (Map.Entry<Object, Long> entry : required.entrySet()) {
            if (available.get(entry.getKey()) < entry.getValue()) {
                throw new IOException("BOUNDED_STORAGE_REFUSED");
            }
        }
    }

    private static long treeBytes(Path root) throws IOException {
        if (!Files.exists(root, LinkOption.NOFOLLOW_LINKS)) return 0;
        long bytes = 0;
        try (Stream<Path> paths = Files.walk(root)) {
            Iterator<Path> iterator = paths.iterator();
            while (iterator.hasNext()) {
                Path path = iterator.next();
                BasicFileAttributes attributes = Files.readAttributes(path, BasicFileAttributes.class,
                        LinkOption.NOFOLLOW_LINKS);
                if (!path.toRealPath().equals(path) || (!attributes.isDirectory() && !attributes.isRegularFile())) {
                    throw new IOException("BOUNDED_STORAGE_REFUSED");
                }
                if (attributes.isRegularFile()) bytes = Math.addExact(bytes, attributes.size());
            }
        }
        return bytes;
    }

    private static void verifyDirectory(Path directory, long start, long end)
            throws IOException, NoSuchAlgorithmException {
        Set<String> allowed = new HashSet<>();
        boolean unfinished = false;
        Path store = commitmentDirectory(directory);
        Set<String> records = new HashSet<>();
        long generation = 0;
        String head = checksum(store.resolve("scope"));
        for (long from = start; from < end; from += HOUR_MS) {
            long to = Math.min(from + HOUR_MS, end);
            String key = windowKey(from, to);
            Path marker = directory.resolve(key + ".receipt");
            Path seal = directory.resolve(key + ".sealed");
            Path csv = directory.resolve(key + ".csv");
            Path part = directory.resolve(key + ".csv.part");
            Path retained = commitmentDirectory(directory).resolve(key + ".committed");
            Path intent = commitmentDirectory(directory).resolve(key + ".prepared");
            for (Path path : new Path[]{retained, intent}) {
                if (Files.exists(path, LinkOption.NOFOLLOW_LINKS)) {
                    if (!regular(path)) throw new IOException("OUTPUT_COLLISION");
                    records.add(path.getFileName().toString());
                }
            }
            if (Files.exists(retained)) {
                String record = regular(intent) ? commitmentRecord(generation + 1, key, head, checksum(intent)) : "";
                if (unfinished || !regular(marker) || !regular(seal) || !regular(csv)
                        || !read(retained).equals(record) || !checksum(intent).equals(checksum(marker))
                        || !checksum(intent).equals(checksum(seal))) {
                    throw new IOException("RECEIPT_MISMATCH");
                }
                generation++;
                head = checksum(retained);
            }
            for (Path path : new Path[]{marker, seal, csv, part}) {
                if (Files.isSymbolicLink(path)) throw new IOException("OUTPUT_COLLISION");
            }
            if (unfinished && Files.exists(intent)) throw new IOException("RECEIPT_MISMATCH");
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
                if (!regular(intent) || !checksum(intent).equals(checksum(seal)))
                    throw new IOException("RECEIPT_MISMATCH");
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
                if (!Files.exists(retained)) unfinished = true;
            } else {
                if (Files.exists(intent)) {
                    String[] prepared = receiptFields(intent, from, to);
                    if (!regular(marker) || !regular(part) || !isFinal(prepared[7])
                            || !"IN_PROGRESS".equals(receiptFields(marker, from, to)[7]))
                        throw new IOException("RECEIPT_MISMATCH");
                    verifyRaw(part, prepared);
                }
                unfinished = true;
                if (Files.exists(csv)) throw new IOException("OUTPUT_COLLISION");
                if (Files.exists(part)) {
                    if (!Files.exists(marker)) throw new IOException("OUTPUT_COLLISION");
                    allowed.add(part.getFileName().toString());
                }
            }
        }
        try (DirectoryStream<Path> paths = Files.newDirectoryStream(directory)) {
            for (Path path : paths) {
                String name = path.getFileName().toString();
                if ((name.endsWith(".csv") || name.endsWith(".csv.part") || name.endsWith(".receipt")
                        || name.endsWith(".sealed")) && !allowed.contains(name)) {
                    throw new IOException("OUTPUT_COLLISION");
                }
            }
        }
        try (DirectoryStream<Path> paths = Files.newDirectoryStream(store)) {
            for (Path path : paths) {
                String name = path.getFileName().toString();
                if (!name.equals("scope") && !name.equals("interrupted") && !records.contains(name))
                    throw new IOException("RECEIPT_MISMATCH");
            }
        }
    }

    private static String windowKey(long from, long to) {
        return String.format(Locale.ROOT, "%013d_%013d", from, to);
    }

    private static String commitmentRecord(long generation, String key, String previous, String receipt) {
        return generation + " " + key + " " + previous + " " + receipt + "\n";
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
            try (DirectoryStream<Path> paths = Files.newDirectoryStream(directory)) {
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
        Path store = commitmentDirectory(directory);
        Path scope = store.resolve("scope");
        String binding = directory + "\n" + requested;
        checkDirectory(store, Files.exists(plan));
        if (!Files.exists(store)) Files.createDirectory(store);
        if (!Files.exists(scope, LinkOption.NOFOLLOW_LINKS)) {
            if (Files.exists(plan)) throw new IOException("RECEIPT_MISMATCH");
            try (DirectoryStream<Path> entries = Files.newDirectoryStream(store)) {
                for (Path entry : entries) {
                    if (!entry.getFileName().toString().equals("interrupted"))
                        throw new IOException("RECEIPT_MISMATCH");
                }
            }
            publish(scope, binding);
            syncDirectory(store.getParent());
        }
        if (!regular(scope) || !binding.equals(read(scope))) throw new IOException("RECEIPT_MISMATCH");
        if (!Files.exists(plan)) {
            try (DirectoryStream<Path> entries = Files.newDirectoryStream(store)) {
                for (Path entry : entries) {
                    String name = entry.getFileName().toString();
                    if (!name.equals("scope") && !name.equals("interrupted"))
                        throw new IOException("RECEIPT_MISMATCH");
                }
            }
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

    private static Path commitmentDirectory(Path directory) {
        return directory.resolveSibling(directory.getFileName() + ".jforex-commitment");
    }

    private static boolean regular(Path path) throws IOException {
        if (!Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) return false;
        BasicFileAttributes attributes = Files.readAttributes(path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        return !attributes.isOther() && path.toRealPath().equals(path);
    }

    private static void checkDirectory(Path path, boolean required) throws IOException {
        if (path.getParent() != null && !path.getParent().toRealPath().equals(path.getParent()))
            throw new IOException("OUTPUT_COLLISION");
        if (Files.exists(path, LinkOption.NOFOLLOW_LINKS)) {
            requirePlainDirectory(path);
        } else if (required) {
            throw new IOException("RECEIPT_MISMATCH");
        }
    }

    private static void requirePlainDirectory(Path path) throws IOException {
        BasicFileAttributes attributes = Files.readAttributes(path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        if (!attributes.isDirectory() || attributes.isSymbolicLink() || attributes.isOther()
                || !path.toRealPath().equals(path))
            throw new IOException("OUTPUT_COLLISION");
    }

    private static Path archiveDirectory(Path directory) throws IOException {
        Path archive = directory.resolve("interrupted");
        checkDirectory(archive, false);
        if (!Files.exists(archive, LinkOption.NOFOLLOW_LINKS)) Files.createDirectory(archive);
        checkDirectory(archive, true);
        return archive;
    }

    private static void syncDirectory(Path directory) throws IOException {
        if (!System.getProperty("os.name").startsWith("Windows")) {
            try (FileChannel channel = FileChannel.open(directory, StandardOpenOption.READ)) {
                channel.force(true);
            }
        }
    }

    private static DirectoryStream<Path> openDirectory(Path directory) throws IOException {
        DirectoryStream<Path> stream = Files.newDirectoryStream(directory.getRoot());
        if (!(stream instanceof SecureDirectoryStream)) {
            stream.close();
            for (Path ancestor = directory; ancestor != null; ancestor = ancestor.getParent())
                requirePlainDirectory(ancestor);
            return Files.newDirectoryStream(directory);
        }
        // Resolve every component relative to an open directory and refuse links.
        for (Path component : directory) {
            try (DirectoryStream<Path> parent = stream) {
                stream = ((SecureDirectoryStream<Path>) parent).newDirectoryStream(component, LinkOption.NOFOLLOW_LINKS);
            }
        }
        return stream;
    }

    private static void archiveStaging(Path source, String key) throws IOException {
        Path directory = source.getParent();
        Path archive = archiveDirectory(directory);
        Path name = Paths.get(key + "." + UUID.randomUUID() + ".incomplete");
        try (DirectoryStream<Path> parent = openDirectory(directory)) {
            if (parent instanceof SecureDirectoryStream) {
                SecureDirectoryStream<Path> handle = (SecureDirectoryStream<Path>) parent;
                try (SecureDirectoryStream<Path> destination = handle.newDirectoryStream(
                        archive.getFileName(), LinkOption.NOFOLLOW_LINKS)) {
                    requireAbsent(destination, name);
                    handle.move(source.getFileName(), destination, name);
                }
            } else {
                // Windows has no SecureDirectoryStream. Require an exclusively controlled private tree.
                checkDirectory(archive, true);
                Files.move(source, archive.resolve(name));
            }
        }
    }

    private static void requireAbsent(SecureDirectoryStream<Path> directory, Path name)
            throws IOException {
        try {
            directory.getFileAttributeView(name, BasicFileAttributeView.class,
                    LinkOption.NOFOLLOW_LINKS).readAttributes();
            throw new IOException("OUTPUT_COLLISION");
        } catch (NoSuchFileException absent) {
            // The UUID destination is unused.
        }
    }

    private static void publish(Path file, String contents) throws IOException {
        Path archive = archiveDirectory(file.getParent());
        Path name = Paths.get(file.getFileName() + "." + UUID.randomUUID() + ".incomplete");
        byte[] bytes = contents.getBytes(StandardCharsets.UTF_8);
        boolean replace = file.toString().endsWith(".receipt");
        try (DirectoryStream<Path> parent = openDirectory(file.getParent())) {
            if (parent instanceof SecureDirectoryStream) {
                SecureDirectoryStream<Path> handle = (SecureDirectoryStream<Path>) parent;
                try (SecureDirectoryStream<Path> staging = handle.newDirectoryStream(
                        archive.getFileName(), LinkOption.NOFOLLOW_LINKS)) {
                    Set<StandardOpenOption> options = EnumSet.of(StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
                    try (SeekableByteChannel channel = staging.newByteChannel(name, options)) {
                        ByteBuffer buffer = ByteBuffer.wrap(bytes);
                        while (buffer.hasRemaining()) channel.write(buffer);
                        if (!(channel instanceof FileChannel)) throw new IOException("LOCAL_IO_FAILURE");
                        ((FileChannel) channel).force(true);
                    }
                    if (!replace) requireAbsent(handle, file.getFileName());
                    staging.move(name, handle, file.getFileName());
                }
            } else {
                checkDirectory(archive, true);
                Path temporary = archive.resolve(name);
                Files.write(temporary, bytes, StandardOpenOption.CREATE_NEW);
                try (FileChannel channel = FileChannel.open(temporary, StandardOpenOption.WRITE)) {
                    channel.force(true);
                }
                checkDirectory(archive, true);
                if (replace) {
                    Files.move(temporary, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
                } else {
                    Files.move(temporary, file);
                }
            }
        }
        syncDirectory(file.getParent());
    }

    private static String receipt(long from, long to, long count, String first, String last,
                                  long size, String digest, String state, long errors,
                                  long excluded, long interruptions) {
        return from + "," + to + "," + count + "," + first + "," + last + "," + size + "," + digest
                + "," + state + "," + errors + "," + excluded + "," + interruptions + "\n";
    }

    private static String capture(IContext context, Path directory, long from, long to,
                                  long generation, String head)
            throws IOException, NoSuchAlgorithmException {
        return capture(context, directory, from, to, generation, head, null);
    }

    private static String capture(IContext context, Path directory, long from, long to,
                                  long generation, String head, JForexHistoryExport bounded)
            throws IOException, NoSuchAlgorithmException {
        String key = windowKey(from, to);
        Path marker = directory.resolve(key + ".receipt");
        Path csv = directory.resolve(key + ".csv");
        Path temporary = directory.resolve(key + ".csv.part");
        Path seal = directory.resolve(key + ".sealed");
        Path store = commitmentDirectory(directory);
        Path intent = store.resolve(key + ".prepared");
        Path committed = store.resolve(key + ".committed");
        if (Files.exists(intent) && !Files.exists(seal)) {
            String[] prepared = receiptFields(intent, from, to);
            if (!isFinal(prepared[7])) throw new IOException("RECEIPT_MISMATCH");
            verifyRaw(temporary, prepared);
            publish(seal, read(intent));
        }
        long errors = 0;
        long interruptions = 0;
        if (Files.exists(seal)) {
            String[] sealed = receiptFields(seal, from, to);
            if (!Files.exists(csv)) Files.move(temporary, csv);
            verifyRaw(csv, sealed);
            if (!read(marker).equals(read(seal))) publish(marker, read(seal));
            if (!Files.exists(committed)) publish(committed, commitmentRecord(generation, key, head, checksum(seal)));
            return sealed[7];
        }
        if (Files.exists(marker)) {
            String[] prior = receiptFields(marker, from, to);
            errors = Long.parseLong(prior[8]);
            interruptions = Long.parseLong(prior[10]);
            if ("IN_PROGRESS".equals(prior[7])) interruptions++;
        }
        if (Files.exists(temporary)) {
            archiveStaging(temporary, key);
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
        if (bounded != null) bounded.checkBounded(directory, Math.addExact(bounded.hourBytes, 65536));
        long csvBytes = 0;
        try (BufferedWriter writer = Files.newBufferedWriter(temporary, StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW)) {
            String header = "epoch_ms,bid,ask,bid_volume,ask_volume\n";
            csvBytes = header.length();
            writer.write(header);
            for (ITick tick : ticks) {
                long stamp = tick.getTime();
                if (stamp < from || stamp >= to) {
                    excluded++;
                    continue;
                }
                String row = stamp + "," + tick.getBid() + "," + tick.getAsk() + ","
                        + tick.getBidVolume() + "," + tick.getAskVolume() + "\n";
                if (bounded != null) {
                    csvBytes = Math.addExact(csvBytes, row.length()); // Numeric CSV is ASCII.
                    if (csvBytes > bounded.hourBytes) throw new IOException("BOUNDED_STORAGE_REFUSED");
                }
                writer.write(row);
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
        syncDirectory(directory);
        publish(intent, row);
        publish(seal, row);
        Files.move(temporary, csv);
        publish(marker, row);
        publish(committed, commitmentRecord(generation, key, head, checksum(seal)));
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
