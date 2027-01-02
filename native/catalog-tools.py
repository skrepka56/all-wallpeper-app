"""Archive just the collection automation and docs, never the artwork or snapshots."""
import hashlib
from pathlib import Path
from time import sleep
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

SOURCE = "https://raw.githubusercontent.com/skrepka56/all-wallpaper/1d1637dfc986c25bb3255a3324d922d51c0fcb74/"
FILES = {
    ".github/catalog.py": "004bf459ff4101e939fc8b7825a15ebef81a3ec4229796872ad4bff6dd96b56c",
    ".github/test_catalog.py": "71fb9673582a12febc22b24245f18c2de235b9301f14c1d892c7ff96a05f3f8c",
    ".github/workflows/catalog.yml": "096b1cde9c4d82be79e955bbbefc59907da51ab73376eaf2034d7cfb023bebfb",
    ".wallpaper/catalog.json": "3ed31985c232f4d4a108d11f98c8efd8e13f2a518ed8f5079b31c95831840e33",
    ".wallpaper/featured.json": "0c1b7a5aeecee16b90c4e4c5f9bb1b0c885978ea1cb2942b4f525731b7893e99",
    ".wallpaper/sources.json": "7bbbf413ab0833f063ea03e0b11a0e3a6fe40a633c92c2547f2d7993a808d71d",
    ".wallpeper/catalog.json": "3ed31985c232f4d4a108d11f98c8efd8e13f2a518ed8f5079b31c95831840e33",
    "README.md": "dd6bbe982c2af9a52821c714b61d5cfeea504bd6f2c21a8130c85894e8bd4dd3",
}
if __name__ == "__main__":
    Path("dist").mkdir(exist_ok=True)
    with ZipFile("dist/All-Wallpaper-Catalog-Tools.zip", "w", compression=ZIP_DEFLATED) as out:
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
