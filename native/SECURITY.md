# Verify a release

Download files only from [GitHub Releases](https://github.com/skrepka56/all-wallpeper-app/releases). Every release package has a matching detached signature ending in `.asc`. The checksum list has its own signature.

## OpenPGP

The pinned primary key fingerprint is **E03B 05FA C121 74E3 4994 8CAE C922 C4B4 C687 ADC5**.

Download `All-Wallpeper-public.asc`, the package and its matching `.asc`. Inspect the key before importing. The following example verifies the Android APK. Substitute the filename for other packages.

```sh
gpg --show-keys --fingerprint All-Wallpeper-public.asc
gpg --import All-Wallpeper-public.asc
gpg --verify All-Wallpeper-Android.apk.asc All-Wallpeper-Android.apk
```

Compare the entire fingerprint with the value above. If it differs, stop. With the full release downloaded, verify the signed checksum list too.

```sh
gpg --verify SHA256SUMS.txt.asc SHA256SUMS.txt
sha256sum --check SHA256SUMS.txt
```

For a single file in Windows PowerShell, compare the result of `Get-FileHash .\All-Wallpeper-Rust-Windows-x64-Portable.exe -Algorithm SHA256` with the matching line of the verified checksum list.

## Android

The package name is `app.allwallpeper.gallery`. The Android release certificate SHA-256 is pinned in [android/cert.sha256](android/cert.sha256). Inspect a downloaded APK with Android SDK Build Tools.

```sh
apksigner verify --verbose --print-certs All-Wallpeper-Android.apk
```

The app requests Internet and wallpaper permissions. You may still see a browser or OS warning about a download from outside the store. The Windows files do not have an Authenticode signature. An OpenPGP signature verifies a file against a release key. It does not confer store approval or guarantee software safety. Keep device protections enabled. If a security tool reports a specific threat, stop and report the filename, version and warning.

## Release process

- Build and emulator jobs do not receive signing keys. Android signing and OpenPGP signing run in separate jobs in the `release-signing` environment on `main`. Keep the two original keys backed up securely. Replacing the Android key can break updates.
- The pinned public key digests in `android/spki.sha256` and `release-spki.sha256` use DER SubjectPublicKeyInfo. These differ from the OpenPGP fingerprint and the Android certificate digest.
- GitHub Actions checks the APK and AAB identity, verifies the upgrade path, tests wallpaper selection in an emulator and launches packaged desktop builds. Setup is installed and uninstalled on a disposable Windows runner.
- A dedicated job updates ClamAV definitions before it downloads the release packages. It scans locally on the runner and rejects incomplete scans. OpenPGP signing covers the checked files and `SHA256SUMS.txt`. The publication job verifies signatures again and compares published bytes with the originals.
- Report a vulnerability privately using the repository security reporting option if available. Do not publish signing material, personal data or private logs in an issue.
