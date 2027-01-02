"""Bundle crate attribution from the exact locked dependency graph, without executing crates."""
import json
from pathlib import Path
import subprocess
import zipfile

root = Path(__file__).resolve().parents[1]
packages = json.loads(subprocess.check_output([
    "cargo", "metadata", "--locked", "--format-version", "1",
    "--manifest-path", str(root / "native/rust/Cargo.toml")
]))["packages"]
index = ["All Wallpeper · Rust Edition", "Includes build and target-specific dependencies.", ""]
out = root / "dist/All-Wallpeper-Rust-Notices.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
    archive.write(root / "LICENSE", "LICENSE.txt")
    for package in sorted(packages, key=lambda p: p["id"]):
        if not package["source"]:
            continue
        src = Path(package["manifest_path"]).parent
        name = package["name"]
        version = package["version"]
        slug = f"{name}-{version}"
        index.extend([slug, package.get("license") or "See license files",
                      ", ".join(package.get("authors", [])), f"https://crates.io/crates/{name}/{version}", ""])
        for p in src.iterdir():
            if p.name.lower().startswith(("license", "licence", "unlicense", "copying", "copyright", "notice", "authors")):
                for f in ([p] if p.is_file() else p.rglob("*")):
                    if f.is_file() and not f.is_symlink() and src in f.resolve().parents:
                        archive.write(f, slug + "/" + f.relative_to(src).as_posix())
    archive.writestr("DEPENDENCIES.txt", "\n".join(index))
print("Packaged notices for", len(packages) - 1, "dependencies")
