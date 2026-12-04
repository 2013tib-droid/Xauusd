import com.dukascopy.api.*;
import java.io.File;
import java.io.PrintStream;
import java.util.*;

/** QA driver: runs JForexHistoryExport.onStart against a deterministic fake IHistory. */
public class Driver {
    static long calls = 0;

    public static void main(String[] a) throws Exception {
        final File files = new File(a[0]);
        final String mode = a.length > 3 ? a[3] : "normal";
        JForexHistoryExport s = new JForexHistoryExport();
        s.startUtc = a[1];
        s.endUtc = a[2];
        s.folder = "qa";
        final IHistory history = (inst, from, to) -> {
            calls++;
            if (mode.startsWith("fail@") && calls == Long.parseLong(mode.substring(5)))
                throw new JFException("injected");
            List<ITick> out = new ArrayList<>();
            long hour = from / 3_600_000L;
            if (mode.equals("empty2") && calls == 2) return out;
            // deterministic ticks: every 997 ms, plus a same-ms duplicate pair, inclusive upper bound
            for (long t = from; t <= to; t += 997) out.add(tick(t, 2000 + (t % 1000) / 100.0));
            out.add(tick(from + 5000, 2001.11));
            out.add(tick(from + 5000, 2001.22));
            out.add(tick(to, 2002.0));            // inclusive upper millisecond (to = chunkEnd - 1)
            if (mode.equals("oob")) out.add(tick(to + 1, 2003.0)); // out of contract
            return out;
        };
        final IConsole console = new IConsole() {
            public PrintStream getOut() { return System.out; }
            public PrintStream getErr() { return System.out; }
        };
        IContext ctx = new IContext() {
            public Set<Instrument> getSubscribedInstruments() { return EnumSet.of(Instrument.XAUUSD); }
            public File getFilesDir() { return files; }
            public IHistory getHistory() { return history; }
            public IConsole getConsole() { return console; }
            public void stop() { System.out.println("STOPPED calls=" + calls); }
        };
        s.onStart(ctx);
    }

    static ITick tick(final long t, final double bid) {
        return new ITick() {
            public long getTime() { return t; }
            public double getBid() { return bid; }
            public double getAsk() { return bid + 0.25; }
            public double getBidVolume() { return 0.00012; }
            public double getAskVolume() { return 1.5; }
        };
    }
}
