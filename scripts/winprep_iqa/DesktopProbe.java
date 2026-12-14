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
    private static final String START = "2020-01-15T14:00:00Z";
    private static final String END = "2020-01-15T15:00:00Z";

    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args[0]);
        run(root, "wrong-instrument", START, END, false, "normal", 0);
        run(root, "invalid-bounds", START, "2020-01-01T00:00:01Z", true, "normal", 0);
        require(!Files.exists(root.resolve("wrong-instrument")) && !Files.exists(root.resolve("invalid-bounds")),
                "Invalid desktop settings wrote output");

        run(root, "ungated-full", "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z", true, "missing", 0);
        run(root, "pilot-for-full", "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z", true, "normal", 0);
        run(root, "wrong-stage-token", "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z", true, "wrong-token", 0);
        require(!Files.exists(root.resolve("ungated-full")) && !Files.exists(root.resolve("pilot-for-full"))
                && !Files.exists(root.resolve("wrong-stage-token")), "Unauthorized full wrote evidence");
        String stem = Instant.parse(START).toEpochMilli() + "_" + Instant.parse(END).toEpochMilli();
        run(root, "resume", START, END, true, "interrupt", 1);
        Path directory = root.resolve("resume");
        Path csv = directory.resolve(stem + ".csv");
        Path receipt = directory.resolve(stem + ".receipt");
        require(Files.readString(receipt).contains("IN_PROGRESS"), "Interrupted receipt missing");
        Files.writeString(directory.resolve(stem + ".csv.part"), "previous staging bytes");
        Files.writeString(csv, "previous published orphan");
        run(root, "resume", START, END, true, "normal", 0);
        require(Files.readString(csv).equals("previous published orphan"), "Orphan bytes changed");
        require(Files.readString(directory.resolve(stem + ".csv.part")).equals("previous staging bytes"),
                "Staging bytes changed");
        require(Files.readString(receipt).contains("IN_PROGRESS"), "Interrupted receipt changed");
        run(root, "staging", START, END, true, "interrupt", 1);
        Path staged = root.resolve("staging").resolve(stem + ".csv.part");
        Files.writeString(staged, "incomplete fixture bytes");
        run(root, "staging", START, END, true, "normal", 1);
        require(!Files.exists(staged), "Uncommitted staging was not moved to the interrupted archive");
        try (java.util.stream.Stream<Path> archived = Files.list(staged.getParent().resolve("interrupted"))) {
            require(archived.anyMatch(path -> {
                try { return Files.readString(path).equals("incomplete fixture bytes"); }
                catch (java.io.IOException error) { throw new AssertionError(error); }
            }), "Uncommitted staging bytes were lost");
        }
        run(root, "staging", START, END, true, "normal", 0);

        Path committed = staged.resolveSibling(stem + ".csv");
        byte[] original = Files.readAllBytes(committed);
        // Simulate a cut after the CSV move and before the final receipt and commitment.
        Files.delete(root.resolve("staging.jforex-commitment").resolve(stem + ".committed"));
        Files.move(committed, staged);
        Files.writeString(staged.resolveSibling(stem + ".receipt"), stem.replace('_', ',')
                + ",0,,,0,,IN_PROGRESS,0,0,1\n");
        run(root, "staging", START, END, true, "normal", 0);
        require(java.util.Arrays.equals(original, Files.readAllBytes(committed)),
                "Sealed interrupted publication did not recover identical bytes");
        run(root, "staging", START, END, true, "changed-session", 0);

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
        exporter.stage = mode.equals("wrong-token") ? "Full" : "Pilot";
        if (!mode.equals("missing")) {
            Instant lo = Instant.parse(start);
            Instant hi = Instant.parse(end);
            Path approval = root.resolve(folder + ".approval");
            if (!Files.exists(approval)) {
                writeApproval(root, approval, exporter, lo, hi, "ACQUIRE-BOUNDED-PILOT");
            }
            exporter.approvalFile = approval.toAbsolutePath().toString();
        }
        if (mode.equals("changed-session")) exporter.sessionId = "4e28c3a2-5209-4d93-bf9d-1a739ed595ec";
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

    private static void writeApproval(Path root, Path approval, JForexHistoryExport exporter,
                                      Instant start, Instant end, String token) throws Exception {
        Files.writeString(approval, "schema=1\nsource=JForex\nsymbol=XAU/USD\nenvironment=DEMO\nstage="
                + exporter.stage + "\napproval=" + token + "\nroot=" + root.toRealPath()
                + "\nfolder=" + exporter.folder + "\nstart_epoch_ms=" + start.toEpochMilli()
                + "\nend_epoch_ms=" + end.toEpochMilli() + "\nchunk_ms=3600000\nsession_id=" + exporter.sessionId
                + "\nclient_build=" + exporter.clientBuild + "\napi_version=" + exporter.apiVersion + "\n");
    }

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static final class InterruptedCapture extends Error {}
}
