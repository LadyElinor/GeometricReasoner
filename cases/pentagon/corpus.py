"""Acquire public records, retain page boundaries and check source integrity."""
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent
GW = "https://nsarchive2.gwu.edu/NSAEBB/NSAEBB348/"
SCANS = ("usbrief", "nytbrief", "wpbrief", "amicibrief", "argument")
URLS = {**{k: GW + k + ".pdf" for k in SCANS},
        "court": "https://www.govinfo.gov/content/pkg/USREPORTS-403/pdf/USREPORTS-403-713.pdf",
        "study": "https://nara-media-001.s3.amazonaws.com/arcmedia/research/pentagon-papers/Pentagon-Papers-Part-I.pdf",
        "second": "https://law.justia.com/cases/federal/appellate-courts/F2/444/544/340930/",
        "dc": "https://law.justia.com/cases/federal/appellate-courts/F2/446/1327/140566/",
        "release": "https://www.archives.gov/press/press-releases/2011-225",
        "nara": "https://www.archives.gov/research/pentagon-papers"}
HTML = {"second": ("Argued June", "IRVING R."), "dc": ("Argued June", "does not justify an injunction."),
        "release": ("On June", "The source document of that leak"),
        "nara": ("On the 40th anniversary", "Files All files")}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def clean(text):
    return " ".join(re.sub(r"(?<=[a-z])-\s*\n(?=[a-z])", "", text).split())


def scan(path, number, dpi):
    ppm = subprocess.check_output(["pdftoppm", "-f", str(number), "-l", str(number),
                                   "-r", str(dpi), "-gray", "-singlefile", path])
    return subprocess.run(["tesseract", "stdin", "stdout", "-l", "eng"], input=ppm,
                          env={**os.environ, "OMP_THREAD_LIMIT": "1"}, check=True,
                          capture_output=True).stdout.decode()


def excerpt(name, raw):
    start, end = HTML[name]
    text = clean(html.unescape(re.sub(r"<[^>]+>", " ", raw.decode())))
    i = text.index(start)
    return text[i:text.index(end, i) + len(end)]


def prepare(folder, fetch=False):
    folder.mkdir(exist_ok=True, parents=True)
    expected = {name: key for key, name in (
        line.split() for line in (ROOT / "pdfs.sha256").read_text().splitlines())}
    pages = {}
    for name, url in URLS.items():
        path = folder / (name + (".htm" if name in HTML else ".pdf"))
        if fetch and not path.exists():
            data = subprocess.check_output(["curl", "--fail", "--silent", "--show-error",
                                            "--location", "--retry", "2", "--max-time", "120", url])
            path.write_bytes(data)
        raw = path.read_bytes()
        if name in HTML:
            pages[name] = [excerpt(name, raw)]
        elif sha(raw) != expected[path.name]:
            raise ValueError(f"source changed: {name}")
        elif name in SCANS:
            info = subprocess.check_output(["pdfinfo", path]).decode()
            count = int(re.search(r"Pages:\s+(\d+)", info)[1])

            def page(n, path=path):
                return clean(scan(path, n, 170))

            with ThreadPoolExecutor(max_workers=5) as pool:
                pages[name] = list(pool.map(page, range(1, count + 1)))
        else:
            output = subprocess.check_output(["pdftotext", path, "-"]).decode()
            pages[name] = [clean(p) for p in output.removesuffix("\f").split("\f")]
    return pages


def fingerprints(pages):
    return {k: sha("\f".join(v).encode()) for k, v in pages.items()}


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    pages = prepare(folder, "--fetch" in sys.argv)
    (folder / "pages.json").write_text(json.dumps(pages))
    print(json.dumps(fingerprints(pages), indent=2))
