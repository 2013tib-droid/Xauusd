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
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.List;
import java.util.Locale;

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
            if (!context.getSubscribedInstruments().contains(Instrument.XAUUSD)) {
                throw new IllegalArgumentException("Subscribe to XAU/USD in the terminal");
            }
            Path directory = context.getFilesDir().toPath().resolve(folder);
            Files.createDirectories(directory);
            try (FileChannel channel = FileChannel.open(directory.resolve(".capture.lock"),
                    StandardOpenOption.CREATE, StandardOpenOption.WRITE);
                 FileLock lock = channel.tryLock()) {
                if (lock == null) throw new IOException("Output folder is already locked");
                bindPlan(directory, start, end);
                long observed = 0;
                long empty = 0;
                for (long from = start.toEpochMilli(); from < end.toEpochMilli(); from += HOUR_MS) {
                    long to = Math.min(from + HOUR_MS, end.toEpochMilli());
                    try {
                        if (capture(context, directory, from, to) > 0) observed++;
                        else empty++;
                    } catch (JFException error) {
                        context.getConsole().getErr().println("History API failure at "
                                + Instant.ofEpochMilli(from) + " (" + error.getClass().getSimpleName() + ")");
                        return;
                    }
                }
                context.getConsole().getOut().println("HDR2 private folder " + directory
                        + " | observed hourly chunks " + observed + " | unclassified empty chunks " + empty);
            }
        } catch (IOException | NoSuchAlgorithmException | RuntimeException error) {
            context.getConsole().getErr().println("HDR2 capture stopped (" + error.getClass().getSimpleName() + ")");
        } finally {
            context.stop();
        }
    }

    private static void bindPlan(Path directory, Instant start, Instant end) throws IOException {
        Path plan = directory.resolve("request.txt");
        String requested = "source=JForex\nsymbol=XAU/USD\nstart=" + start + "\nend_exclusive=" + end
                + "\nchunk_ms=" + HOUR_MS + "\n";
        if (Files.exists(plan)) {
            if (!requested.equals(new String(Files.readAllBytes(plan), StandardCharsets.UTF_8))) throw new IOException("Prior request differs");
        } else {
            Path temporary = directory.resolve("request.part");
            Files.write(temporary, requested.getBytes(StandardCharsets.UTF_8));
            Files.move(temporary, plan, StandardCopyOption.ATOMIC_MOVE);
        }
    }

    private static long capture(IContext context, Path directory, long from, long to)
            throws JFException, IOException, NoSuchAlgorithmException {
        String key = String.format(Locale.ROOT, "%013d_%013d", from, to);
        Path receipt = directory.resolve(key + ".receipt");
        Path csv = directory.resolve(key + ".csv");
        if (Files.exists(receipt)) {
            String[] prior = new String(Files.readAllBytes(receipt), StandardCharsets.UTF_8).trim().split(",", -1);
            if (prior.length != 7 || Long.parseLong(prior[0]) != from || Long.parseLong(prior[1]) != to
                    || Long.parseLong(prior[5]) != Files.size(csv) || !prior[6].equals(checksum(csv))) {
                throw new IOException("Prior receipt or raw file differs");
            }
            long count = Long.parseLong(prior[2]);
            if (count > 0) return count;
            Files.delete(receipt);
        }
        List<ITick> ticks = context.getHistory().getTicks(Instrument.XAUUSD, from, to - 1);
        if (ticks == null) throw new IOException("History returned null");
        Path temporary = directory.resolve(key + ".csv.part");
        long count = 0;
        long first = Long.MAX_VALUE;
        long last = Long.MIN_VALUE;
        try (BufferedWriter writer = Files.newBufferedWriter(temporary, StandardCharsets.UTF_8)) {
            writer.write("epoch_ms,bid,ask,bid_volume,ask_volume\n");
            for (ITick tick : ticks) {
                long stamp = tick.getTime();
                if (stamp < from || stamp >= to) continue;
                writer.write(stamp + "," + tick.getBid() + "," + tick.getAsk() + ","
                        + tick.getBidVolume() + "," + tick.getAskVolume() + "\n");
                first = Math.min(first, stamp);
                last = Math.max(last, stamp);
                count++;
            }
        }
        String row = from + "," + to + "," + count + "," + (count == 0 ? "" : first) + ","
                + (count == 0 ? "" : last) + "," + Files.size(temporary) + "," + checksum(temporary) + "\n";
        Files.move(temporary, csv, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        Path receiptTemporary = directory.resolve(key + ".receipt.part");
        Files.write(receiptTemporary, row.getBytes(StandardCharsets.UTF_8));
        Files.move(receiptTemporary, receipt, StandardCopyOption.ATOMIC_MOVE);
        return count;
    }

    private static String checksum(Path file) throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
        }
        StringBuilder hex = new StringBuilder();
        for (byte value : digest.digest()) hex.append(String.format(Locale.ROOT, "%02x", value & 0xff));
        return hex.toString();
    }

    @Override public void onStop() {}
    @Override public void onTick(Instrument instrument, ITick tick) {}
    @Override public void onBar(Instrument instrument, Period period, IBar ask, IBar bid) {}
    @Override public void onMessage(IMessage message) {}
    @Override public void onAccount(IAccount account) {}
}
