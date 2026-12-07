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
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Independent low-storage IQA harness: drives the candidate exporter in stage "Bounded".
 * Synthetic only; the vendor API is replaced by in-process proxies.
 *
 * args: root folder day(YYYY-MM-DD) systemPath cachePath stagingBytes cacheBytes hourBytes ticksFile mode approval
 *   mode: normal | cachegrow=N | stopafter=K | leak
 *   approval: write | keep | none | tamper
 */
public class BoundedHarness {
    public static void main(String[] a) throws Exception {
        Path root = Paths.get(a[0]);
        String folder = a[1];
        Instant start = Instant.parse(a[2] + "T00:00:00Z");
        Instant end = start.plusSeconds(86400);
        Path system = Paths.get(a[3]).toAbsolutePath().normalize();
        boolean realSpace = a[9].equals("real-space");
        long available = a[9].equals("shared-volume") ? 20_000_000_000L + 4 * 1024 * 1024 : 100_000_000_000L;
        // Test data uses real volume identity, with controlled free-space readings.
        // Bind-mount tests probe actual usable space outside the synthetic system path.
        JForexHistoryExport exporter = new JForexHistoryExport((path, store) ->
                realSpace && !path.equals(system) ? store.getUsableSpace() : available);
        exporter.startUtc = start.toString();
        exporter.endUtc = end.toString();
        exporter.folder = folder;
        exporter.environment = "DEMO";
        exporter.clientBuild = "4.1.0";
        exporter.apiVersion = "2.13.99";
        exporter.sessionId = "5b0c1a52-6a2f-4c35-9a3e-1f2d3c4b5a69";
        exporter.stage = "Bounded";
        exporter.systemPath = a[3];
        exporter.cachePath = a[4];
        exporter.stagingBytes = Long.parseLong(a[5]);
        exporter.cacheBytes = Long.parseLong(a[6]);
        exporter.hourBytes = Long.parseLong(a[7]);
        String mode = a[9];
        String approvalMode = a[10];
        Path approval = root.resolve(folder + ".approval");
        if (approvalMode.equals("write") || approvalMode.equals("tamper")) {
            String text = "schema=1\nsource=JForex\nsymbol=XAU/USD\nenvironment=DEMO\nstage=Bounded"
                    + "\napproval=ACQUIRE-BOUNDED-UTC-DAY\nroot=" + root.toRealPath() + "\nfolder=" + folder
                    + "\nstart_epoch_ms=" + start.toEpochMilli() + "\nend_epoch_ms=" + end.toEpochMilli()
                    + "\nchunk_ms=3600000\nsession_id=" + exporter.sessionId + "\nclient_build=4.1.0"
                    + "\napi_version=2.13.99\nsystem_path=" + a[3] + "\ncache_path=" + a[4]
                    + "\nstaging_bytes=" + a[5] + "\ncache_bytes=" + a[6] + "\nhour_bytes="
                    + (approvalMode.equals("tamper") ? Long.toString(Long.parseLong(a[7]) * 2) : a[7]) + "\n";
            Files.writeString(approval, text);
        }
        if (!approvalMode.equals("none")) exporter.approvalFile = approval.toAbsolutePath().toString();

        List<String[]> rows = new ArrayList<>();
        for (String line : Files.readAllLines(Paths.get(a[8]))) {
            if (!line.isBlank()) rows.add(line.split(","));
        }
        int[] calls = {0};
        long grow = mode.startsWith("cachegrow=") ? Long.parseLong(mode.substring(10)) : 0;
        int stopAfter = mode.startsWith("stopafter=") ? Integer.parseInt(mode.substring(10)) : Integer.MAX_VALUE;
        Path cache = Paths.get(a[4]);
        IHistory history = proxy(IHistory.class, (obj, method, args) -> {
            calls[0]++;
            long from = (Long) args[1];
            long to = (Long) args[2];
            if (grow > 0) {
                Files.write(cache.resolve("vendor-" + calls[0] + ".bin"), new byte[(int) grow],
                        StandardOpenOption.CREATE_NEW);
            }
            List<ITick> out = new ArrayList<>();
            for (String[] r : rows) {
                long t = Long.parseLong(r[0]);
                boolean inside = t >= from && t <= to;
                if (inside || (mode.equals("leak") && t == to + 1)) {
                    double[] v = {Double.parseDouble(r[1]), Double.parseDouble(r[2]),
                                  Double.parseDouble(r[3]), Double.parseDouble(r[4])};
                    out.add(proxy(ITick.class, (tick, field, ignored) -> {
                        switch (field.getName()) {
                            case "getTime": return t;
                            case "getBid": return v[0];
                            case "getAsk": return v[1];
                            case "getBidVolume": return v[2];
                            case "getAskVolume": return v[3];
                            default: throw new AssertionError(field.getName());
                        }
                    }));
                }
            }
            return out;
        });
        ByteArrayOutputStream err = new ByteArrayOutputStream();
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        PrintStream errStream = new PrintStream(err, true, StandardCharsets.UTF_8);
        PrintStream outStream = new PrintStream(out, true, StandardCharsets.UTF_8);
        IConsole console = proxy(IConsole.class, (obj, method, args) ->
                method.getName().equals("getErr") ? errStream : outStream);
        IContext context = proxy(IContext.class, (obj, method, args) -> {
            switch (method.getName()) {
                case "getSubscribedInstruments": return Collections.singleton(Instrument.XAUUSD);
                case "getFilesDir": return root.toFile();
                case "getConsole": return console;
                case "getHistory": return history;
                case "isStopped": return calls[0] >= stopAfter;
                case "stop": return null;
                default: throw new AssertionError(method.getName());
            }
        });
        if (mode.equals("unknown-volume-platform")) System.setProperty("os.name", "Unidentified");
        exporter.onStart(context);
        System.out.println("CALLS=" + calls[0]);
        System.out.println("ERR=" + err.toString(StandardCharsets.UTF_8).trim().replace('\n', '|'));
        System.out.println("OUT=" + out.toString(StandardCharsets.UTF_8).trim().replace('\n', '|'));
    }

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }
}
