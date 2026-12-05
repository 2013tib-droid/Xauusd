import com.dukascopy.api.*;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Collections;
import java.util.Set;

/** Direct invocation of the retired desktop strategy with a synthetic provider. */
public class LegacyDesktopRefusal {
    static <T> T mock(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler));
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("legacy-jforex-");
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        PrintStream logging = new PrintStream(output);
        int[] requests = {0};
        IConsole console = mock(IConsole.class, (proxy, method, actual) -> logging);
        IHistory history = mock(IHistory.class, (proxy, method, actual) -> {
            if (!method.getName().equals("getTicks")) throw new AssertionError(method);
            requests[0]++;
            return Collections.emptyList();
        });
        IContext context = mock(IContext.class, (proxy, method, actual) -> {
            switch (method.getName()) {
                case "getConsole": return console;
                case "getHistory": return history;
                case "getFilesDir": return root.toFile();
                case "getSubscribedInstruments": return Set.of(Instrument.XAUUSD);
                case "stop": return null;
                default: throw new AssertionError(method);
            }
        });
        JForexHistoryProbe legacy = new JForexHistoryProbe();
        legacy.approval = "ACQUIRE-BOUNDED-PILOT";
        legacy.environment = "DEMO";
        legacy.day = "";
        legacy.onStart(context);
        legacy.day = "2021-11-08";
        legacy.onStart(context);
        int expected = Integer.parseInt(args[0]);
        if (requests[0] != expected || (expected == 0 && !output.toString().contains("AUTHORIZATION_REQUIRED")))
            throw new AssertionError("Unexpected legacy console output or mocked request count: " + requests[0]);
        System.out.println("Direct legacy strategy, blank date plus older date: mocked requests=" + requests[0]);
    }
}
