"""Bounded, optional NGA intake. Catalog IDs, never prompts, select the host and file."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from http.client import HTTPException
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler
from uuid import UUID

from PIL import Image

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache" / "collage" / "nga"
INDEX = ROOT / "assets" / "collage" / "archive.json"
PREFIX = "photos/nga/"
LIMIT = 2_000_000


@lru_cache(maxsize=1)
def index():
    data = json.loads(INDEX.read_text(encoding="utf-8"))
    aliases = {term: group[0] for group in data["subjects"] for term in group}
    by_subject = defaultdict(list)
    for uid, (_, _, _, subjects) in data["records"].items():
        for subject in subjects:
            by_subject[subject].append(uid)
    return aliases, dict(by_subject), data["records"]


def source(uid):
    return f"https://api.nga.gov/iiif/{UUID(uid)}/full/!850,850/0/default.jpg"


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "Unexpected redirect", headers, fp)


def read(key, digest):
    uid = key.removeprefix(PREFIX).removesuffix(".jpg")
    if uid not in index()[2] or key != PREFIX + uid + ".jpg":
        raise ValueError("Unknown archive asset")
    path = CACHE / (uid + ".jpg")
    if path.stat().st_size > LIMIT:
        raise ValueError("Oversized archive asset")
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("Archive digest mismatch")
    return data


def acquire(uid, fetch):
    path = CACHE / (uid + ".jpg")
    stamp = path.with_suffix(".sha256")
    if stamp.is_file():
        try:
            digest = stamp.read_text("ascii").strip()
            read(PREFIX + uid + ".jpg", digest)
            return digest
        except (ValueError, OSError):
            pass
    if not fetch:
        return None
    with build_opener(DirectOnly()).open(source(uid), timeout=3) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Oversized download")
    with Image.open(BytesIO(data)) as image:
        if image.format != "JPEG" or min(image.size) < 280 or max(image.size) > 850:
            raise ValueError("Invalid NGA rendition")
        image.load()
    digest = sha256(data).hexdigest()
    CACHE.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(path)
    stamp.write_text(digest, encoding="ascii")
    return digest


class Archive:
    def __init__(self):
        self.remaining = 3 if os.getenv("RMR_NGA") == "1" else 0

    def select(self, tokens, text):
        if not self.remaining and not CACHE.is_dir():
            return None
        aliases, lookup, records = index()
        hits = {w: aliases[w] for w in tokens if w in aliases}
        topics = set(hits.values())
        options = {uid for topic in topics for uid in lookup.get(topic, ())}
        if not options:
            return None

        def rank(uid):
            title, _, kind, subjects = records[uid]
            return (-len(topics.intersection(subjects)), kind != "Photograph",
                    len(subjects), sha256((text + uid).encode()).digest())

        uid = min(options, key=rank)
        try:
            digest = acquire(uid, False)
            if not digest and self.remaining:
                self.remaining -= 1
                digest = acquire(uid, True)
        except (OSError, HTTPException, ValueError, Image.DecompressionBombError):
            self.remaining = 0  # one outage should not delay every scene
            return None
        if not digest:
            return None
        title, artist, _, subjects = records[uid]
        return PREFIX + uid + ".jpg", {
            "creator": artist + " — National Gallery of Art, Washington (Open Access)",
            "title": title, "license": "Public Domain", "source": source(uid),
            "sha256": digest,
        }, {w for w, topic in hits.items() if topic in subjects}
