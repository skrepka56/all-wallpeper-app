"""Inspect application metadata and code on the runner that built the packages."""
import os
from pathlib import Path
import sys
import zipfile


def check(path, owner):
    endpoints = (
        f"https://api.github.com/repos/{owner}/all-wallpaper/git/trees/",
        f"https://raw.githubusercontent.com/{owner}/all-wallpaper/main/",
    )

    def inspect(data, label, allow_endpoints=False):
        for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
            if allow_endpoints:
                for url in endpoints:
                    data = data.replace(url.encode(encoding), b"")
            if owner.lower().encode(encoding) in data.lower():
                raise ValueError(f"Account identifier outside repository links in {label}")

    def inspect_code(data, label):
        if not all(url.encode() in data for url in endpoints):
            raise ValueError(f"Missing wallpaper repository URL in {label}")
        inspect(data, label, allow_endpoints=True)

    if path.suffix in (".apk", ".aab"):
        bundle = path.suffix == ".aab"
        manifest = "base/manifest/AndroidManifest.xml" if bundle else "AndroidManifest.xml"
        dex = "base/dex/classes.dex" if bundle else "classes.dex"
        with zipfile.ZipFile(path) as archive:
            app_id = "app.allwallpeper.gallery"
            if archive.read(("base/" if bundle else "") + "assets/LICENSE") != Path("LICENSE").read_bytes():
                raise ValueError("Missing or inconsistent Android license")
            content = archive.read(manifest)
            if not any(app_id.encode(enc) in content for enc in ("utf-8", "utf-16-le")):
                raise ValueError("Unexpected Android application ID")
            inspect_code(archive.read(dex), dex)
            for item in archive.infolist():
                inspect(item.filename.encode(), "ZIP entry name")
                if item.filename != dex:
                    inspect(archive.read(item), item.filename)
    else:
        # Only examine the executable produced locally in this build.
        from PyInstaller.archive.readers import CArchiveReader
        archive = CArchiveReader(str(path))
        for entry in ("licenses/All-Wallpaper/LICENSE", "licenses/All-Wallpaper/THIRD_PARTY.md",
                      "licenses/Qt/LGPL-3", "licenses/Qt/GPL-3"):
            source = Path("native/desktop/licenses" if "/Qt/" in entry else ".") / Path(entry).name
            if archive.extract(os.path.normpath(entry)) != source.read_bytes():
                raise ValueError(f"Missing or inconsistent license: {entry}")
        inspect_code(archive.extract("main"), "desktop main")
        inspect(archive.extract("catalog.json"), "bundled catalog")
        for name in archive.toc:
            inspect(name.encode(), "archive entry name")
            if name.endswith(".pyz"):
                modules = archive.open_embedded_archive(name)
                if "install" in modules.toc:
                    inspect(modules.extract("install", raw=True), "desktop install module")
        if path.suffix.lower() == ".exe":
            # pefile is installed by PyInstaller on Windows.
            import pefile
            with pefile.PE(str(path), fast_load=True) as exe:
                exe.parse_data_directories(
                    directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]]
                )
                companies = []
                for group in exe.FileInfo:
                    for field in group:
                        for table in getattr(field, "StringTable", []):
                            companies.append(table.entries.get(b"CompanyName"))
                            for value in table.entries.values():
                                inspect(value, "Windows VERSIONINFO")
                if not companies or any(company not in (b"All Wallpaper", b"All Wallpaper Project")
                                        for company in companies):
                    raise ValueError("Unexpected company in Windows VERSIONINFO")
    print(f"PASS: account identifier limited to wallpaper repository links in {path.name}")


if __name__ == "__main__":
    account = os.environ.get("GITHUB_REPOSITORY_OWNER")
    if not account:
        # Support local builds from the same checked-out sources.
        import re
        match = re.search(r'https://api[.]github[.]com/repos/([^/]+)/all-wallpaper/git/trees/',
                          Path('native/desktop/main.py').read_text(encoding='utf-8'))
        account = match.group(1) if match else None
    if not account or len(sys.argv) < 2:
        raise SystemExit("Expected GITHUB_REPOSITORY_OWNER and one or more build outputs")
    for argument in sys.argv[1:]:
        check(Path(argument), account)
