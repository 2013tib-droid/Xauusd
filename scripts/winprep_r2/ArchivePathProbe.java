import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Instant;
import java.util.Locale;
import java.util.stream.Stream;

/** Refusal must preserve the staged bytes and avoid publishing outside the capture folder. */
public class ArchivePathProbe extends IndependentDesktopProbe {
    public static void main(String[] args) throws Exception {
        Path output = Files.createDirectories(Paths.get(args[0])).toRealPath();
        Path root = Files.createDirectory(output.resolve("root"));
        Path approvals = Files.createDirectory(output.resolve("approvals"));
        Path outside = Files.createDirectory(output.resolve("outside"));
        Path folder = root.resolve("archive-test");
        long start = Instant.parse(S).toEpochMilli();
        String key = String.format(Locale.ROOT, "%013d_%013d", start, start + 3_600_000);
        Run first = new Run(root, approvals, "archive-test", "Pilot", S, E, PILOT, 1);
        first.mode = "interrupt";
        first.writeApproval();
        first.execute();
        Path staging = folder.resolve(key + ".csv.part");
        Files.writeString(staging, "original synthetic staging");
        Path archive = folder.resolve("interrupted");
        try (Stream<Path> entries = Files.list(archive)) {
            for (Path entry : (Iterable<Path>) entries::iterator) Files.delete(entry);
        }
        Files.delete(archive);

        Run resume = new Run(root, approvals, "archive-test", "Pilot", S, E, PILOT, 1);
        Files.writeString(archive, "occupied archive path");
        expect("Occupied archive path", resume.execute(), 0, false);
        check("Occupied path and staging preserved", Files.readString(archive).equals("occupied archive path")
                && Files.readString(staging).equals("original synthetic staging"));
        Files.delete(archive);

        if (System.getProperty("os.name").startsWith("Windows")) {
            Process command = new ProcessBuilder("cmd.exe", "/c", "mklink", "/J",
                    archive.toString(), outside.toString()).inheritIO().start();
            if (command.waitFor() != 0) throw new AssertionError("Unable to create synthetic Windows junction");
        } else {
            Files.createSymbolicLink(archive, outside);
            Path linkedRoot = Files.createSymbolicLink(output.resolve("linked-root"), root);
            expect("Symlinked ancestor", new Run(linkedRoot, approvals, "archive-test", "Pilot",
                    S, E, PILOT, 1).execute(), 0, false);
        }
        expect("Redirected archive", resume.execute(), 0, false);
        try (Stream<Path> files = Files.list(outside)) {
            check("Redirect leaves outside empty and staging intact", !files.findAny().isPresent()
                    && Files.readString(staging).equals("original synthetic staging"));
        }
        resume.exporter.folder = "../outside";
        expect("Traversal in folder setting", resume.execute(), 0, false);
        if (failures != 0) System.exit(1);
    }
}
