import com.dukascopy.api.IConsole;
import com.dukascopy.api.IContext;
import com.dukascopy.api.IHistory;
import com.dukascopy.api.ITick;
import com.dukascopy.api.Instrument;
import com.dukascopy.api.JFException;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Instant;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Synthetic adaptation of the independent QA JForex stub scenarios. */
public class JForexHistoryProbe {
    private static final String SESSION = "f26dd7ef-34a0-4e38-8e0f-7a4b1669fcd3";
    private static final String OTHER_SESSION = "4e28c3a2-5209-4d93-bf9d-1a739ed595ec";
    private static final long START = Instant.parse("2026-11-01T00:00:00Z").toEpochMilli();
    private static final long HOUR = 3_600_000;

    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args[0]);
        run(root, "errors", SESSION, "DEMO", "3.6.51", "error", 2, "HISTORY_API_ERROR");
        require(receipt(root, "errors", 1)[8].equals("1"), "API failure count");
        run(root, "errors", OTHER_SESSION, "DEMO", "3.6.51", "clean", 0, "AUTHORIZATION_REQUIRED");
        run(root, "errors", SESSION, "LIVE", "3.6.51", "clean", 0, "AUTHORIZATION_REQUIRED");
        run(root, "errors", SESSION, "DEMO", "3.6.52", "clean", 0, "AUTHORIZATION_REQUIRED");
        run(root, "errors", SESSION, "DEMO", "3.6.51", "clean", 1, "observed hourly chunks 2");
        String[] repaired = receipt(root, "errors", 1);
        require(repaired[7].equals("OBSERVED") && repaired[8].equals("1"), "Recovered error count");

        run(root, "excluded", SESSION, "DEMO", "3.6.51", "excluded", 2, "excluded-row chunks 2");
        String[] excluded = receipt(root, "excluded", 0);
        require(excluded[7].equals("UNEXPECTED_OUT_OF_WINDOW_ROWS") && excluded[9].equals("1"), "Excluded count");
        run(root, "excluded", SESSION, "DEMO", "3.6.51", "clean", 0, "excluded-row chunks 2");
        run(root, "interrupted", SESSION, "DEMO", "3.6.51", "interrupt", 2, "");
        require(receipt(root, "interrupted", 1)[7].equals("IN_PROGRESS"), "Interrupt checkpoint");
        run(root, "interrupted", SESSION, "DEMO", "3.6.51", "clean", 1, "observed hourly chunks 2");
        require(receipt(root, "interrupted", 1)[10].equals("1"), "Interruption count after resume");

        run(root, "clean", SESSION, "DEMO", "3.6.51", "clean", 2, "observed hourly chunks 2");
        require(Arrays.equals(Files.readAllBytes(chunk(root, "errors", 1, ".csv")),
                Files.readAllBytes(chunk(root, "clean", 1, ".csv"))), "Resumed CSV bytes");
        Files.write(chunk(root, "clean", 1, ".csv"), new byte[]{0});
        run(root, "clean", SESSION, "DEMO", "3.6.51", "clean", 0, "RAW_FINGERPRINT_MISMATCH");
        System.out.println("JForex synthetic resume, exclusions, errors, interruption and tamper checks passed");
    }

    private static Path chunk(Path root, String folder, int part, String extension) {
        long from = START + part * HOUR;
        return root.resolve(folder).resolve(from + "_" + (from + HOUR) + extension);
    }

    private static String[] receipt(Path root, String folder, int part) throws Exception {
        return new String(Files.readAllBytes(chunk(root, folder, part, ".receipt")), StandardCharsets.UTF_8)
                .trim().split(",", -1);
    }

    private static void run(Path root, String folder, String session, String environment, String build,
                            String scenario, int expectedCalls, String message) throws Exception {
        JForexHistoryExport export = new JForexHistoryExport();
        export.startUtc = "2026-11-01T00:00:00Z";
        export.endUtc = "2026-12-01T00:00:00Z";
        export.folder = folder;
        export.environment = environment;
        export.apiVersion = "2.13.99";
        export.clientBuild = build;
        export.sessionId = session;
        export.stage = "Full";
        Path approval = root.resolve(folder + ".approval");
        if (!Files.exists(approval)) {
            String data = "schema=1\nsource=JForex\nsymbol=XAU/USD\nenvironment=DEMO\nstage=Full"
                    + "\napproval=ACQUIRE-2020-01-TO-2026-11\nroot=" + root.toRealPath()
                    + "\nfolder=" + folder + "\nstart_epoch_ms=" + START
                    + "\nend_epoch_ms=" + Instant.parse(export.endUtc).toEpochMilli()
                    + "\nchunk_ms=3600000\nsession_id=" + session + "\nclient_build=" + build
                    + "\napi_version=2.13.99\n";
            Files.write(approval, data.getBytes(StandardCharsets.UTF_8));
        }
        export.approvalFile = approval.toAbsolutePath().toString();
        int[] calls = {0};
        int[] chunks = {0};
        ByteArrayOutputStream log = new ByteArrayOutputStream();
        PrintStream stream = new PrintStream(log, true, "UTF-8");
        IHistory history = proxy(IHistory.class, (ignored, method, arguments) -> {
            require(method.getName().equals("getTicks"), "Unexpected history API");
            calls[0]++;
            long from = (Long) arguments[1];
            long to = (Long) arguments[2];
            if (calls[0] == 2 && scenario.equals("error")) throw new JFException("private fixture exception");
            if (calls[0] == 2 && scenario.equals("interrupt")) throw new SimulatedInterrupt();
            require(to - from == HOUR - 1, "Incorrect inclusive JForex range");
            List<ITick> result = Arrays.asList(tick(from), tick(to), tick(to + 1));
            return scenario.equals("excluded") ? result : result.subList(0, 2);
        });
        IConsole console = proxy(IConsole.class, (ignored, method, arguments) -> stream);
        IContext context = proxy(IContext.class, (ignored, method, arguments) -> {
            switch (method.getName()) {
                case "getSubscribedInstruments": return Collections.singleton(Instrument.XAUUSD);
                case "getFilesDir": return root.toFile();
                case "getHistory": return history;
                case "getConsole": return console;
                case "isStopped": return ++chunks[0] > 2;
                case "stop": return null;
                default: throw new AssertionError(method.getName());
            }
        });
        try {
            export.onStart(context);
        } catch (SimulatedInterrupt error) {
            require(scenario.equals("interrupt"), "Unexpected interruption");
        }
        String output = log.toString("UTF-8");
        require(calls[0] == expectedCalls, "Unexpected history call count: " + output);
        require(output.contains(message) && !output.contains("private fixture exception"), output);
    }

    private static ITick tick(long time) {
        return proxy(ITick.class, (ignored, method, arguments) -> {
            switch (method.getName()) {
                case "getTime": return time;
                case "getBid": return 2000.0;
                case "getAsk": return 2000.25;
                case "getBidVolume": return 0.00012;
                case "getAskVolume": return 1.5;
                default: throw new AssertionError(method.getName());
            }
        });
    }

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static final class SimulatedInterrupt extends Error {}
}
