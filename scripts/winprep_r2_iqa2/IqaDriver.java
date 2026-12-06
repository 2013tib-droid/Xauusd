import com.dukascopy.api.IConsole;
import com.dukascopy.api.IContext;
import com.dukascopy.api.IHistory;
import com.dukascopy.api.IStrategy;
import com.dukascopy.api.ITick;
import com.dukascopy.api.Instrument;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Independent driver for the HDR2 WINPREP R2 second QA pass.
 *
 * Runs any IStrategy (the unmodified exporter or a retired entry point) against an
 * IContext built only from java.lang.reflect.Proxy. History is synthetic: three ticks
 * per requested hour, identical on every run. No vendor client, network or account.
 *
 * Usage: IqaDriver CLASS FILES_DIR STOP_AFTER_CALLS [field=value ...]
 *   STOP_AFTER_CALLS: context.isStopped() turns true once this many history calls
 *                     were answered (-1 = never).
 * Prints one line: IQA2 calls=N first=EPOCH|- stopped=BOOL err=<text> out=<text>
 */
public class IqaDriver {
    public static void main(String[] args) throws Exception {
        IStrategy strategy = (IStrategy) Class.forName(args[0]).getDeclaredConstructor().newInstance();
        File files = new File(args[1]);
        final int stopAfter = Integer.parseInt(args[2]);
        for (int i = 3; i < args.length; i++) {
            int split = args[i].indexOf('=');
            Field field = strategy.getClass().getField(args[i].substring(0, split));
            field.set(strategy, args[i].substring(split + 1));
        }
        final List<Long> calls = new ArrayList<>();
        final boolean[] stopped = {false};
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ByteArrayOutputStream err = new ByteArrayOutputStream();
        final PrintStream outStream = new PrintStream(out, true, "UTF-8");
        final PrintStream errStream = new PrintStream(err, true, "UTF-8");

        final IHistory history = proxy(IHistory.class, (self, method, a) -> {
            if (method.getName().equals("getTicks") && a != null && a.length == 3 && a[1] instanceof Long) {
                long from = (Long) a[1];
                calls.add(from);
                List<ITick> ticks = new ArrayList<>();
                for (int k = 1; k <= 3; k++) ticks.add(tick(from + 1000L * k, 1500.0 + (from / 3_600_000L % 97) + k));
                return ticks;
            }
            throw new UnsupportedOperationException("IQA2 driver: unexpected history call " + method.getName());
        });
        final IConsole console = proxy(IConsole.class, (self, method, a) -> {
            if (method.getName().equals("getOut")) return outStream;
            if (method.getName().equals("getErr")) return errStream;
            return defaultValue(method);
        });
        IContext context = proxy(IContext.class, (self, method, a) -> {
            switch (method.getName()) {
                case "getFilesDir": return files;
                case "getSubscribedInstruments": return Collections.singleton(Instrument.XAUUSD);
                case "getConsole": return console;
                case "getHistory": return history;
                case "isStopped": return stopped[0] || (stopAfter >= 0 && calls.size() >= stopAfter);
                case "stop": stopped[0] = true; return null;
                default:
                    // Any order, engine or account API is outside a read-only export.
                    if (method.getName().contains("Engine") || method.getName().contains("Account"))
                        throw new AssertionError("IQA2 driver: forbidden context call " + method.getName());
                    return defaultValue(method);
            }
        });
        strategy.onStart(context);
        System.out.println("IQA2 calls=" + calls.size() + " first=" + (calls.isEmpty() ? "-" : calls.get(0))
                + " stopped=" + stopped[0]
                + " err=" + new String(err.toByteArray(), StandardCharsets.UTF_8).trim().replace('\n', '|')
                + " out=" + new String(out.toByteArray(), StandardCharsets.UTF_8).trim().replace('\n', '|'));
    }

    private static ITick tick(long time, double bid) {
        return proxy(ITick.class, (self, method, a) -> {
            switch (method.getName()) {
                case "getTime": return time;
                case "getBid": return bid;
                case "getAsk": return bid + 0.25;
                case "getBidVolume": return 1.0;
                case "getAskVolume": return 2.0;
                default: return defaultValue(method);
            }
        });
    }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        InvocationHandler guarded = (self, method, a) -> {
            if (method.getDeclaringClass() == Object.class) {
                switch (method.getName()) {
                    case "hashCode": return System.identityHashCode(self);
                    case "equals": return self == a[0];
                    case "toString": return "IQA2-" + type.getSimpleName();
                    default: return null;
                }
            }
            return handler.invoke(self, method, a);
        };
        return (T) Proxy.newProxyInstance(IqaDriver.class.getClassLoader(), new Class<?>[]{type}, guarded);
    }

    private static Object defaultValue(Method method) {
        Class<?> type = method.getReturnType();
        if (!type.isPrimitive() || type == void.class) return null;
        if (type == boolean.class) return false;
        if (type == char.class) return '\0';
        if (type == double.class) return 0.0d;
        if (type == float.class) return 0.0f;
        if (type == long.class) return 0L;
        if (type == short.class) return (short) 0;
        if (type == byte.class) return (byte) 0;
        return 0;
    }
}
