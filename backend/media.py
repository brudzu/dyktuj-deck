"""Local media I/O. All executable paths and command names are fixed."""
import asyncio
import base64
import contextlib
import json
import os
import time
import wave
from array import array
from pathlib import Path

from models import NoteError
from notes import parse_transcript

NULL = asyncio.subprocess.DEVNULL
PIPE = asyncio.subprocess.PIPE
WHISPER = Path(__file__).resolve().parents[1] / "bin" / "whisper-cli"


def audio_env():
    runtime = f"/run/user/{os.getuid()}"
    return dict(os.environ, XDG_RUNTIME_DIR=runtime, LC_ALL="C.UTF-8",
                GAMESCOPE_WAYLAND_DISPLAY=os.getenv("GAMESCOPE_WAYLAND_DISPLAY") or "gamescope-0")


async def terminate(proc):
    if proc and proc.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), 2)
        except asyncio.TimeoutError:
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
            await proc.wait()


async def output(*args, timeout=5):
    proc = await asyncio.create_subprocess_exec(*args, stdin=NULL, stdout=PIPE, stderr=NULL, env=audio_env())
    try:
        data, _ = await asyncio.wait_for(proc.communicate(), timeout)
        if proc.returncode:
            raise OSError("media tool failed")
        return data
    finally:
        await terminate(proc)


async def microphones():
    raw = await output("/usr/bin/pactl", "--format=json", "list", "sources")
    return [dict(key=r["name"], name=r.get("description", r["name"]))
            for r in json.loads(raw) if not r["name"].endswith(".monitor")]


async def resolve_mic(key):
    if not key:
        key = (await output("/usr/bin/pactl", "get-default-source")).decode().strip()
    if key not in [r["key"] for r in await microphones()]:
        raise NoteError("mic")
    return key


class Recorder:
    """Keep the WAV header current so an interrupted note remains playable."""
    def __init__(self, path):
        self.path = path
        self.frames = self.peak = self.level = 0
        self.proc = self.task = None
        self.error = ""
        self.stopping = False
        self.ready = asyncio.Event()

    @property
    def ms(self):
        return self.frames // 16

    async def open(self, key):
        node = await resolve_mic(key)
        self.proc = await asyncio.create_subprocess_exec(
            "/usr/bin/pw-record", "--target", node, "--rate=16000", "--channels=1",
            "--format=s16", "--raw", "-", stdin=NULL, stdout=PIPE, stderr=NULL, env=audio_env())
        self.task = asyncio.create_task(self._pump())
        await asyncio.wait_for(self.ready.wait(), 4)
        if self.error or self.proc.returncode is not None:
            raise NoteError("mic")

    async def _pump(self):
        carry = b""
        try:
            with wave.open(str(self.path), "wb") as stream:
                stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                while data := await asyncio.wait_for(self.proc.stdout.read(6400), 5):
                    buf = carry + data
                    even = len(buf) & ~1
                    buf, carry = buf[:even], buf[even:]
                    if not buf:
                        continue
                    stream.writeframes(buf)
                    self.frames += len(buf) // 2
                    samples = array("h", buf)
                    peak = max(max(samples), -min(samples))
                    self.peak = max(peak, self.peak)
                    self.level = min(100, int((peak / 32768)**0.5 * 130))
                    self.ready.set()
        except (OSError, asyncio.TimeoutError):
            self.error = "interrupted"
        finally:
            self.ready.set()
            if not self.stopping:
                self.error = "interrupted"

    async def close(self):
        self.stopping = True
        await terminate(self.proc)
        if self.task:
            await self.task
        self.level = 0


async def screenshot(target):
    # Gamescope is asynchronous. Type 1 requests the game plane, excluding Steam UI.
    await output("/usr/bin/gamescopectl", "screenshot", str(target), "1", timeout=4)
    for _ in range(60):
        try:
            with target.open("rb") as f:
                if f.read(8) == b"\x89PNG\r\n\x1a\n":
                    f.seek(-8, 2)
                    if f.read(4) == b"IEND":
                        return
        except OSError:
            pass
        await asyncio.sleep(.075)
    raise NoteError("shotFailed")


async def preview(png, full):
    bounds = "1280:800" if full else "440:275"
    jpeg = await output("/usr/bin/ffmpeg", "-nostdin", "-v", "error", "-threads", "1",
                        "-i", str(png), "-vf", f"scale={bounds}:force_original_aspect_ratio=decrease",
                        "-frames:v", "1", "-threads", "1", "-q:v", "5" if full else "7",
                        "-c:v", "mjpeg", "-f", "image2pipe", "-")
    if not jpeg or len(jpeg) > 1600000:
        raise NoteError("shotFailed")
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")


async def play(path):
    return await asyncio.create_subprocess_exec("/usr/bin/pw-play", str(path),
        env=audio_env(), stdin=NULL, stdout=NULL, stderr=NULL)


async def transcribe(models, wav, note, eco):
    started = time.monotonic()
    if not wav.is_file():
        raise NoteError("noAudio")
    model = await asyncio.to_thread(models.checked, note["model"])
    executable = WHISPER
    if not os.access(executable, os.X_OK):
        # Some ZIP extractors discard execute bits. Only use the bundled binary.
        if not executable.is_file():
            raise NoteError("binary")
        try:
            executable.chmod(0o755)
        except OSError:
            # Decky may keep its plugin directory read-only.
            import shutil
            executable = models.path.parent / "whisper-cli"
            tmp = executable.with_suffix(".tmp")
            tmp.unlink(missing_ok=True)
            shutil.copyfile(WHISPER, tmp)
            tmp.chmod(0o700)
            tmp.replace(executable)
    prefix = wav.parent / "whisper"
    result = prefix.with_suffix(".json")
    result.unlink(missing_ok=True)
    args = ["/usr/bin/nice", "-n", "16" if eco else "8", str(executable), "-ng", "-m", str(model),
            "-l", note["lang"], "-t", "2" if eco else "4", "-bs", "5",
            "-oj", "-of", str(prefix), "-f", str(wav)]
    if note["prompt"].strip():
        args.extend(["--prompt", note["prompt"].strip()])
    proc = await asyncio.create_subprocess_exec(*args, stdin=NULL, stdout=NULL, stderr=NULL)
    try:
        if await asyncio.wait_for(proc.wait(), 3600) != 0 or not result.exists():
            raise NoteError("whisper")
        title, parts = parse_transcript(json.loads(result.read_text("utf-8")), note["lang"])
        return title, parts, round(time.monotonic()-started, 2)
    finally:
        await terminate(proc)
        result.unlink(missing_ok=True)
