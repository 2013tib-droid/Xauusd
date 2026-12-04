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
import java.util.Collections;

public class DesktopProbe {
    private static final String START = "2020-01-01T00:00:00Z";
    private static final String END = "2020-01-01T01:00:00Z";

    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args[0]);
        run(root, "wrong-instrument", START, END, false, "normal", 0);
        run(root, "invalid-bounds", START, "2020-01-01T00:00:01Z", true, "normal", 0);
        require(!Files.exists(root.resolve("wrong-instrument")) && !Files.exists(root.resolve("invalid-bounds")),
                "Invalid desktop settings wrote output");

        run(root, "ungated-full", START, "2026-12-01T00:00:00Z", true, "normal", 1);
        System.out.println("JF-FULL reproduced: full desktop range accepted, stopped after one synthetic SDK call");
        String stem = Instant.parse(START).toEpochMilli() + "_" + Instant.parse(END).toEpochMilli();
        run(root, "resume", START, END, true, "interrupt", 1);
        Path directory = root.resolve("resume");
        Path csv = directory.resolve(stem + ".csv");
        Path receipt = directory.resolve(stem + ".receipt");
        require(Files.readString(receipt).contains("IN_PROGRESS"), "Interrupted receipt missing");
        Files.writeString(directory.resolve(stem + ".csv.part"), "previous staging bytes");
        Files.writeString(csv, "previous published orphan");
        run(root, "resume", START, END, true, "normal", 1);
        require(!Files.readString(csv).contains("previous published orphan"), "Expected orphan replacement");
        run(root, "resume", START, END, true, "normal", 0);
        System.out.println("JF-ORPHAN reproduced: editor restart replaced orphan and preserved finalized checkpoint on next restart");

        run(root, "null-api", START, END, true, "null", 1);
        require(Files.readString(root.resolve("null-api").resolve(stem + ".receipt")).contains("HISTORY_API_ERROR"),
                "Null history was not classified as API failure");
        System.out.println("JF-REJECT passed: wrong instrument, invalid bounds and null history handled");
    }

    private static void run(Path root, String folder, String start, String end, boolean subscribed,
                            String mode, int expectedCalls) throws Exception {
        JForexHistoryExport exporter = new JForexHistoryExport();
        exporter.startUtc = start;
        exporter.endUtc = end;
        exporter.folder = folder;
        exporter.environment = "DEMO";
        exporter.clientBuild = "4.1.0";
        exporter.apiVersion = "2.13.99";
        exporter.sessionId = "f26dd7ef-34a0-4e38-8e0f-7a4b1669fcd3";
        int[] calls = {0};
        IHistory history = proxy(IHistory.class, (obj, method, args) -> {
            require(method.getName().equals("getTicks") && args[0] == Instrument.XAUUSD, "Unexpected history API");
            calls[0]++;
            if (mode.equals("interrupt")) throw new InterruptedCapture();
            if (mode.equals("null")) return null;
            return Collections.singletonList(proxy(ITick.class, (tick, field, ignored) -> {
                switch (field.getName()) {
                    case "getTime": return args[1];
                    case "getBid": return 2000.0;
                    case "getAsk": return 2001.0;
                    case "getBidVolume": return 1.0;
                    case "getAskVolume": return 2.0;
                    default: throw new AssertionError(field.getName());
                }
            }));
        });
        ByteArrayOutputStream log = new ByteArrayOutputStream();
        IConsole console = proxy(IConsole.class, (obj, method, args) -> new PrintStream(log));
        IContext context = proxy(IContext.class, (obj, method, args) -> {
            switch (method.getName()) {
                case "getSubscribedInstruments":
                    return Collections.singleton(subscribed ? Instrument.XAUUSD : Instrument.EURUSD);
                case "getFilesDir": return root.toFile();
                case "getConsole": return console;
                case "getHistory": return history;
                case "isStopped": return calls[0] > 0;
                case "stop": return null;
                default: throw new AssertionError(method.getName());
            }
        });
        try {
            exporter.onStart(context);
        } catch (InterruptedCapture error) {
            require(mode.equals("interrupt"), "Unexpected interruption");
        }
        require(calls[0] == expectedCalls, folder + " " + log.toString(StandardCharsets.UTF_8));
    }

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static final class InterruptedCapture extends Error {}
}
