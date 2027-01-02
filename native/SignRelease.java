import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.interfaces.RSAPrivateCrtKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.RSAPublicKeySpec;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Date;
import java.util.List;

import org.bouncycastle.bcpg.ArmoredOutputStream;
import org.bouncycastle.bcpg.HashAlgorithmTags;
import org.bouncycastle.bcpg.sig.KeyFlags;
import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.openpgp.PGPKeyPair;
import org.bouncycastle.openpgp.PGPPublicKey;
import org.bouncycastle.openpgp.PGPSignature;
import org.bouncycastle.openpgp.PGPSignatureGenerator;
import org.bouncycastle.openpgp.PGPSignatureSubpacketGenerator;
import org.bouncycastle.openpgp.operator.jcajce.JcaPGPContentSignerBuilder;
import org.bouncycastle.openpgp.operator.jcajce.JcaPGPKeyPair;

/** Run from packages/. The signing key is read in memory and never exported. */
public final class SignRelease {
    private static final String USER_ID = "All Wallpeper (All Wallpeper Project)";
    // The OpenPGP creation time participates in the fingerprint and must stay fixed.
    private static final Instant CREATED = Instant.parse("2026-01-01T00:00:00Z");
    private static final BouncyCastleProvider BC = new BouncyCastleProvider();
    private static final List<String> FILES = List.of(
        "All-Wallpaper-Android.apk",
        "All-Wallpaper-Android.aab",
        "All-Wallpaper-Python-Windows-x64-Portable.exe",
        "All-Wallpaper-Python-Windows-x64-Setup.exe",
        "All-Wallpaper-Rust-Windows-x64-Portable.exe",
        "All-Wallpaper-Rust-Windows-x64-Setup.exe",
        "All-Wallpaper-Python-Linux-x86_64.AppImage",
        "All-Wallpaper-Python-Linux-amd64.deb",
        "All-Wallpaper-Rust-Linux-x86_64.AppImage",
        "All-Wallpaper-Rust-Linux-amd64.deb",
        "All-Wallpaper-Web.html",
        "All-Wallpaper-iOS-Simulator.zip",
        "All-Wallpaper-iOS-Unsigned.zip",
        "All-Wallpaper-Rust-Notices.zip",
        "All-Wallpaper-Catalog-Tools.zip",
        "SHA256SUMS.txt"
    );

    private static PGPKeyPair loadKey() throws Exception {
        String encoded = System.getenv("RELEASE_KEY_B64");
        if (encoded == null || encoded.isBlank()) {
            throw new IllegalStateException("Missing RELEASE_KEY_B64");
        }
        byte[] der = Base64.getDecoder().decode(encoded);
        try {
            KeyFactory rsa = KeyFactory.getInstance("RSA");
            RSAPrivateCrtKey secret = (RSAPrivateCrtKey) rsa.generatePrivate(new PKCS8EncodedKeySpec(der));
            if (secret.getModulus().bitLength() != 3072) {
                throw new IllegalArgumentException("Expected an RSA-3072 signing key");
            }
            var publicSpec = new RSAPublicKeySpec(secret.getModulus(), secret.getPublicExponent());
            var pair = new KeyPair(rsa.generatePublic(publicSpec), secret);
            String actual = java.util.HexFormat.of().formatHex(java.security.MessageDigest
                    .getInstance("SHA-256").digest(pair.getPublic().getEncoded()));
            if (!actual.equals(Files.readString(Path.of("../native/release-spki.sha256")).strip())) {
                throw new IllegalArgumentException("OpenPGP key changed. Refusing to sign.");
            }
            return new JcaPGPKeyPair(PGPPublicKey.RSA_GENERAL, pair, Date.from(CREATED));
        } finally {
            Arrays.fill(der, (byte) 0);
        }
    }

    private static PGPSignatureGenerator signer(PGPKeyPair key, int type) throws Exception {
        var builder = new JcaPGPContentSignerBuilder(key.getPublicKey().getAlgorithm(),
                                                    HashAlgorithmTags.SHA256).setProvider(BC);
        var generator = new PGPSignatureGenerator(builder);
        generator.init(type, key.getPrivateKey());
        var packets = new PGPSignatureSubpacketGenerator();
        packets.setIssuerFingerprint(false, key.getPublicKey());
        if (type == PGPSignature.POSITIVE_CERTIFICATION) {
            packets.setSignatureCreationTime(false, Date.from(CREATED));
            packets.setKeyFlags(false, KeyFlags.CERTIFY_OTHER | KeyFlags.SIGN_DATA);
            packets.setPrimaryUserID(false, true);
        } else {
            packets.setSignatureCreationTime(false, new Date());
        }
        generator.setHashedSubpackets(packets.generate());
        return generator;
    }

    public static void main(String[] args) throws Exception {
        for (String name : FILES) {
            Path file = Path.of(name);
            if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS) || Files.size(file) == 0) {
                throw new IllegalStateException("Missing or invalid release file: " + name);
            }
        }
        PGPKeyPair key = loadKey();
        PGPPublicKey pub = key.getPublicKey();
        var certification = signer(key, PGPSignature.POSITIVE_CERTIFICATION)
            .generateCertification(USER_ID, pub);
        PGPPublicKey certified = PGPPublicKey.addCertification(pub, USER_ID, certification);
        try (OutputStream file = Files.newOutputStream(Path.of("All-Wallpaper-public.asc"),
                                                       StandardOpenOption.CREATE_NEW);
             var armor = new ArmoredOutputStream(file)) {
            certified.encode(armor);
        }

        byte[] buffer = new byte[65536];
        for (String name : FILES) {
            var signature = signer(key, PGPSignature.BINARY_DOCUMENT);
            try (InputStream input = Files.newInputStream(Path.of(name), LinkOption.NOFOLLOW_LINKS)) {
                int count;
                while ((count = input.read(buffer)) != -1) {
                    signature.update(buffer, 0, count);
                }
            }
            try (OutputStream file = Files.newOutputStream(Path.of(name + ".asc"),
                                                           StandardOpenOption.CREATE_NEW);
                 var armor = new ArmoredOutputStream(file)) {
                signature.generate().encode(armor);
            }
        }
    }
}
