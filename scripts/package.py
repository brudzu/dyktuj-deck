#!/usr/bin/env python3
"""Build a Decky ZIP using an explicit allowlist, without user data or models."""
import hashlib
import json
from pathlib import Path
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
META = json.loads((ROOT / "package.json").read_text())
OUT = ROOT / "artifacts"
NAME = "Dyktuj-Deck"
FILES = ["main.py", "plugin.json", "package.json", "README.md", "TESTING.md", "NOTICE.md",
         "backend/media.py", "backend/models.py", "backend/notes.py", "backend/service.py",
         "backend/worker.py", "dist/index.js", "bin/whisper-cli", "bin/WHISPER-LICENSE"]


def build():
    OUT.mkdir(exist_ok=True)
    artifact = OUT / f"{NAME}-{META['version']}.zip"
    files = {f: ROOT/f for f in FILES}
    files["licenses/decky-api.txt"] = ROOT/"node_modules/@decky/api/LICENSE"
    files["licenses/react-icons.txt"] = ROOT/"node_modules/react-icons/LICENSE"
    for src in (ROOT/"node_modules/@decky/api/src").glob("*.ts"):
        files["licenses/decky-api-src/"+src.name] = src
    if (ROOT/"bin/GGML-LICENSE").is_file():
        files["bin/GGML-LICENSE"] = ROOT/"bin/GGML-LICENSE"
    binary = files["bin/whisper-cli"]
    if not binary.is_file():
        raise SystemExit("Run scripts/build-whisper.sh first")
    with binary.open("rb") as f:
        header = f.read(20)
        if header[:5] != b"\x7fELF\x02" or header[18:20] != b"\x3e\x00":
            raise SystemExit("Expected the Linux x86-64 build")
    with zipfile.ZipFile(artifact, "w") as archive:
        for dest, path in sorted(files.items()):
            data = path.read_bytes()
            if dest=="dist/index.js":
                data = data.partition(b"//# sourceMappingURL=")[0]
            info = zipfile.ZipInfo(NAME+"/"+dest)
            info.create_system = 3
            mode = 0o755 if dest=="bin/whisper-cli" else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(artifact) as archive:
        assert archive.testzip() is None
        assert json.loads(archive.read(NAME+"/plugin.json"))["flags"] == []
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    artifact.with_suffix(".zip.sha256").write_text(f"{digest}  {artifact.name}\n")
    print(f"{artifact} ({artifact.stat().st_size} bytes) SHA256 {digest}")


if __name__ == "__main__":
    build()
