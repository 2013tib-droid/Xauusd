import java.nio.file.*;
public class FileStoreProbe { public static void main(String[] a) throws Exception {
  FileStore x = Files.getFileStore(Paths.get(a[0])), y = Files.getFileStore(Paths.get(a[1]));
  System.out.println("equals=" + x.equals(y) + " x=" + x + " y=" + y + " usableX=" + x.getUsableSpace());
}}
