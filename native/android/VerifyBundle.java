import java.io.*;
import java.nio.file.*;
import java.security.cert.*;
import java.util.jar.*;

class VerifyBundle {
    public static void main(String[] args) throws Exception {
        Certificate expected;
        try (var input = Files.newInputStream(Path.of(args[1]))) {
            expected = CertificateFactory.getInstance("X.509").generateCertificate(input);
        }
        try (var jar = new JarFile(args[0], true)) {
            if (jar.getEntry("base/dex/classes.dex") == null ||
                jar.getEntry("base/manifest/AndroidManifest.xml") == null)
                throw new IOException("Missing app module");
            for (var e : java.util.Collections.list(jar.entries())) {
                if (e.isDirectory() || e.getName().matches("(?i)META-INF/(MANIFEST[.]MF|[^/]+[.](RSA|SF))"))
                    continue;
                try (var in = jar.getInputStream(e)) { in.transferTo(OutputStream.nullOutputStream()); }
                var certs = e.getCertificates();
                if (certs == null || certs.length != 1 || !expected.equals(certs[0]))
                    throw new SecurityException("Unsigned entry or wrong signer: " + e.getName());
            }
        }
        System.out.println("PASS: Android bundle signed with the APK certificate");
    }
}
