"""Reject a dependency on a separately installed Visual C++ runtime at process startup."""
from pathlib import Path
import re
import sys
import pefile

binary = Path(f"dist/All-Wallpaper-{sys.argv[1]}-Windows-x64-Portable.exe")
with pefile.PE(str(binary), fast_load=True) as app:
    if app.FILE_HEADER.Machine != 0x8664 or app.OPTIONAL_HEADER.Subsystem != 2:
        raise SystemExit("Expected an x64 Windows GUI executable")
    app.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]
    ])
    imports = {entry.dll.decode("ascii").lower()
               for table in ["DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"]
               for entry in getattr(app, table, ())}
    print("Windows imports", sorted(imports))
    if not imports or any(re.match(r"(vcruntime|msvcp|msvcr|concrt)\d+", name) for name in imports):
        raise SystemExit("A separate Visual C++ runtime may be needed")
print("PASS portable startup dependencies", binary)
