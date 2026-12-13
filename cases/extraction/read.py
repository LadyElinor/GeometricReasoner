"""Download pinned public records or verify a local copy. No reference labels."""
import hashlib
import html
import re
import subprocess
from pathlib import Path
from urllib.request import urlopen

DIGESTS = {file: sha for sha, file in (
    line.split() for line in Path(__file__).with_name("sources.sha256").read_text().splitlines()
)}
ROOT = "https://www.nasa.gov/"


def url(name):
    folder = "history/rogersrep/"
    if name.endswith(".jpg"):
        folder = "wp-content/uploads/static/" + folder
    return ROOT + folder + name


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(folder, fetch=False):
    folder = Path(folder)
    if fetch:
        folder.mkdir(parents=True, exist_ok=True)
    texts = {}
    for name, expected in DIGESTS.items():
        path = folder / name
        if fetch and not path.exists():
            with urlopen(url(name), timeout=45) as response:
                data = response.read()
            if digest(data) != expected:
                raise ValueError(f"source changed: {name}")
            path.write_bytes(data)
        data = path.read_bytes()
        if digest(data) != expected:
            raise ValueError(f"source changed: {name}")
        if name.endswith(".jpg"):
            raw = subprocess.run(
                ["tesseract", "stdin", "stdout", "-l", "eng"],
                input=data, capture_output=True, check=True,
            ).stdout.decode()
        else:
            raw = html.unescape(re.sub(r"<[^>]+>", " ", data.decode("latin1")))
        texts[name] = " ".join(raw.split())
    return texts
