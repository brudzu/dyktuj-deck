"""Only files from this pinned catalogue may be downloaded or executed by Whisper."""
import hashlib
import os
import shutil
import threading
import urllib.request
from pathlib import Path

REVISION = "5359861c739e955e79d9a303bcbc70fb988958b1"
CATALOG = {
    "large-v3-turbo": ("Large v3 Turbo", 1624555275, "1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69"),
    "large-v3-turbo-q8_0": ("Turbo Q8", 874188075, "317eb69c11673c9de1e1f0d459b253999804ec71ac4c23c17ecf5fbe24e259a1"),
    "large-v3-turbo-q5_0": ("Turbo Q5", 574041195, "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2"),
    "small": ("Small", 487601967, "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b"),
    "large-v3": ("Large v3", 3095033483, "64d182b440b98d5203c4f9bd541544d84c605196c4f7b845dfa11fb23594d1e2"),
}


class NoteError(Exception):
    """Stable error code, translated by the frontend."""


class Models:
    def __init__(self, path: Path):
        self.path = path
        path.mkdir(exist_ok=True, mode=0o700)
        self.verified = {}
        self.progress = None
        self.cancel = threading.Event()

    def file(self, key):
        if key not in CATALOG:
            raise NoteError("invalid")
        return self.path / f"ggml-{key}.bin"

    def present(self, key):
        p = self.file(key)
        return p.is_file() and not p.is_symlink() and p.stat().st_size == CATALOG[key][1]

    def list(self):
        return [dict(key=k, name=v[0], size=v[1], installed=self.present(k)) for k,v in CATALOG.items()]

    def checked(self, key):
        if not self.present(key):
            raise NoteError("missing")
        p = self.file(key)
        st = p.stat()
        stamp = st.st_ino, st.st_mtime_ns, st.st_ctime_ns
        if self.verified.get(key) != stamp:
            h = hashlib.sha256()
            with p.open("rb") as f:
                while data := f.read(1024 * 1024):
                    h.update(data)
            if h.hexdigest() != CATALOG[key][2]:
                raise NoteError("checksum")
            self.verified[key] = stamp
        return p

    def download(self, key):
        p = self.file(key)
        _, size, digest = CATALOG[key]
        if shutil.disk_usage(self.path).free < size + 256 * 1024**2:
            raise NoteError("space")
        url = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/{REVISION}/{p.name}"
        tmp = p.with_suffix(".bin.part")
        count = 0
        h = hashlib.sha256()
        tmp.unlink(missing_ok=True)
        try:
            with urllib.request.urlopen(url, timeout=30) as resp, tmp.open("xb") as f:
                if resp.status != 200 or not resp.url.startswith("https://"):
                    raise NoteError("network")
                while buf := resp.read(512 * 1024):
                    if self.cancel.is_set():
                        raise NoteError("cancelled")
                    count += len(buf)
                    if count > size:
                        raise NoteError("checksum")
                    f.write(buf)
                    h.update(buf)
                    self.progress = dict(key=key, percent=count * 100 // size)
                f.flush()
                os.fsync(f.fileno())
            if count != size or h.hexdigest() != digest:
                raise NoteError("checksum")
            if self.cancel.is_set():
                raise NoteError("cancelled")
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)
