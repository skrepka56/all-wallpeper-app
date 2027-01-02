"""Archive just the collection automation and docs, never the artwork or snapshots."""
import hashlib
from pathlib import Path
from time import sleep
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

SOURCE = "https://raw.githubusercontent.com/skrepka56/all-wallpeper/313643fa567e12574f08b7169ba0e787a2f40c35/"
FILES = {
    ".github/catalog.py": "071a86f73efcb2fe5675f187a00b15fc121c382ad056f73df51c6a8c1bbb6d92",
    ".github/test_catalog.py": "71fb9673582a12febc22b24245f18c2de235b9301f14c1d892c7ff96a05f3f8c",
    ".github/workflows/catalog.yml": "89132a106a6b7bfb965d6b34f38b7384b34e46899568017989d1cfec36af8eb6",
    ".wallpeper/catalog.json": "3ed31985c232f4d4a108d11f98c8efd8e13f2a518ed8f5079b31c95831840e33",
    ".wallpeper/featured.json": "0c1b7a5aeecee16b90c4e4c5f9bb1b0c885978ea1cb2942b4f525731b7893e99",
    ".wallpeper/sources.json": "7bbbf413ab0833f063ea03e0b11a0e3a6fe40a633c92c2547f2d7993a808d71d",
    "README.md": "a95fe59da16520a169120df9c3476ecd4fc368b1674db6b0c75bd179dc8f7cbb",
}
if __name__ == "__main__":
    Path("dist").mkdir(exist_ok=True)
    with ZipFile("dist/All-Wallpeper-Catalog-Tools.zip", "w", compression=ZIP_DEFLATED) as out:
        for path, digest in FILES.items():
            for attempt in range(3):
                try:
                    with urlopen(SOURCE + path, timeout=45) as response:
                        data = response.read(1_000_000)
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    sleep(2 ** attempt)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Unexpected collection file " + path)
            out.writestr(path, data)
        out.writestr("SOURCE.txt", SOURCE + "\n")
