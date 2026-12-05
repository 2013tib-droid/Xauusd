import com.dukascopy.api.*;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** In-terminal JForex history probe. Writes only to the strategy sandbox. */
public class JForexHistoryProbe implements IStrategy {
    private static final String[] DAYS = {
        "2020-03-09", "2021-11-08", "2022-12-27", "2023-03-13",
        "2024-11-04", "2025-03-10", "2026-03-09", "2026-11-30"
    };

    @Configurable("Select a documented UTC day YYYY-MM-DD (blank = eight fixed probes)")
    public String day = "";

    @Configurable("Approved bounded pilot acknowledgement")
    public String approval = "";

    @Configurable("Owner-attested demo environment")
    public String environment = "";

    @Override
    public void onStart(IContext context) throws JFException {
        Path directory;
        try {
            if (!"ACQUIRE-BOUNDED-PILOT".equals(approval) || !"DEMO".equals(environment)
                    || (!day.isEmpty() && !java.util.Arrays.asList(DAYS).contains(day))) {
                throw new IllegalArgumentException("Explicit approval for a documented demo pilot is required");
            }
            if (!context.getSubscribedInstruments().contains(Instrument.XAUUSD)) {
                throw new IllegalArgumentException("Activate XAU/USD in the terminal first");
            }
            directory = Files.createTempDirectory(context.getFilesDir().toPath(), "phase-02b-alt-");
            try (BufferedWriter summary = Files.newBufferedWriter(directory.resolve("coverage.csv"),
                    StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW)) {
                summary.write("start_utc,end_exclusive_utc,status,rows,unique_observed_minutes,"
                        + "first_epoch_ms,last_epoch_ms,regressions,nonpositive_or_nonfinite_quote,"
                        + "negative_spread_rows,file,sha256,expected_active_minutes,missing_ratio\n");
                for (String sample : day.isEmpty() ? DAYS : new String[]{day}) {
                    Instant start = Instant.parse(sample + "T14:00:00Z");
                    Instant end = start.plusSeconds(3600);
                    List<ITick> ticks;
                    try {
                        ticks = context.getHistory().getTicks(
                                Instrument.XAUUSD, start.toEpochMilli(), end.toEpochMilli() - 1);
                    } catch (JFException e) {
                        summary.write(start + "," + end + ",API_ERROR,,,,,,,,,,,\n");
                        context.getConsole().getErr().println("History request failed for " + start
                                + " (" + e.getClass().getSimpleName() + ")");
                        continue;
                    }
                    capture(ticks, start, end, directory, summary);
                    summary.flush();
                }
            }
            Files.write(directory.resolve("metadata.txt"),
                    java.util.Arrays.asList("provider=Dukascopy JForex IHistory", "symbol=XAU/USD",
                            "timestamp=UTC epoch milliseconds", "retrieved_at_utc=" + Instant.now()),
                    StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
            context.getConsole().getOut().println("Private probe directory " + directory);
        } catch (IOException | NoSuchAlgorithmException | IllegalArgumentException e) {
            context.getConsole().getErr().println("Probe failed (" + e.getClass().getSimpleName() + ")");
        } finally {
            context.stop();
        }
    }

    private static void capture(List<ITick> ticks, Instant start, Instant end, Path directory,
                                BufferedWriter summary) throws IOException, NoSuchAlgorithmException {
        Path file = directory.resolve(start.toString().substring(0, 10) + "_ticks.csv");
        long first = Long.MAX_VALUE;
        long last = Long.MIN_VALUE;
        long previous = Long.MIN_VALUE;
        int count = 0;
        int regressions = 0;
        int invalid = 0;
        int negative = 0;
        Set<Long> minutes = new HashSet<>();
        try (BufferedWriter writer = Files.newBufferedWriter(file, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW)) {
            writer.write("epoch_ms,bid,ask,bid_volume,ask_volume\n");
            for (ITick tick : ticks) {
                long time = tick.getTime();
                if (time < start.toEpochMilli() || time >= end.toEpochMilli()) {
                    continue;
                }
                double bid = tick.getBid();
                double ask = tick.getAsk();
                writer.write(time + "," + bid + "," + ask + "," + tick.getBidVolume() + ","
                        + tick.getAskVolume() + "\n");
                count++;
                minutes.add(time / 60000);
                first = Math.min(first, time);
                last = Math.max(last, time);
                if (time < previous) regressions++;
                if (!Double.isFinite(bid) || !Double.isFinite(ask) || bid <= 0 || ask <= 0) invalid++;
                if (ask < bid) negative++;
                previous = time;
            }
        }
        String status = count > 0 ? "OBSERVED" : (ticks.isEmpty() ? "EMPTY" : "OUTSIDE_WINDOW");
        summary.write(start + "," + end + "," + status + "," + count + "," + minutes.size() + ","
                + (count == 0 ? "" : first) + "," + (count == 0 ? "" : last) + ","
                + regressions + "," + invalid + "," + negative + "," + file.getFileName() + ","
                + checksum(file) + ",,\n");
    }

    private static String checksum(Path file) throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[8192];
            int size;
            while ((size = input.read(buffer)) != -1) {
                digest.update(buffer, 0, size);
            }
        }
        StringBuilder result = new StringBuilder();
        for (byte value : digest.digest()) result.append(String.format("%02x", value & 0xff));
        return result.toString();
    }

    @Override public void onStop() {}
    @Override public void onTick(Instrument instrument, ITick tick) {}
    @Override public void onBar(Instrument instrument, Period period, IBar ask, IBar bid) {}
    @Override public void onMessage(IMessage message) {}
    @Override public void onAccount(IAccount account) {}
}
