"""Single writer for preferences, recordings, screenshots and the durable queue."""
import asyncio
import contextlib
import json
import shutil
import time
import uuid

import media
from models import Models, NoteError
from notes import Library


class Service:
    def __init__(self, root, emit):
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lib = Library(root)
        self.db = self.lib.db
        self.prefs = self.lib.prefs
        self.models = Models(root / "models")
        self.emit = emit
        self.rec = self.recording = self.working = None
        self.playing = self.player = self.downloader = None
        self.shots = set()
        self.lock = asyncio.Lock()
        self.app = self.game = ""
        self.last_contact = 0
        self.force_queue = False
        self.wake = asyncio.Event()
        self.worker = self.guard = None
        self.closing = False

    def start(self):
        self.worker = asyncio.create_task(self._queue())
        self.guard = asyncio.create_task(self._watch())
        self.wake.set()

    def status(self):
        return dict(recording=self.recording, ms=self.rec.ms if self.rec else 0,
                    level=self.rec.level if self.rec else 0, working=self.working, playing=self.playing,
                    queued=self.db.execute("SELECT COUNT(*) FROM notes WHERE state='queued'").fetchone()[0],
                    downloading=self.models.progress, app=self.app, game=self.game,
                    prefs=self.prefs.copy(), models=self.models.list())

    def signal(self, name, nid=None, **extra):
        if not self.closing:
            self.emit(dict(kind=name, id=nid, **extra))

    async def _watch(self):
        while True:
            await asyncio.sleep(.2 if self.rec else 1)
            if self.rec and not self.lock.locked():
                # Stop if the frontend disappeared, the stream failed or the Deck slept.
                disconnected = time.time() - self.last_contact > 25
                if disconnected or self.rec.error or self.rec.ms >= 30*60*1000:
                    async with self.lock:
                        if self.rec:
                            await self._stop(interrupted=disconnected or bool(self.rec.error))
                elif self.rec:
                    self.signal("level", self.recording, ms=self.rec.ms, level=self.rec.level)
            if self.player and self.player.returncode is not None:
                self.signal("played" if self.player.returncode == 0 else "playFailed", self.playing)
                self.player = self.playing = None

    def _active(self):
        return self.last_contact > time.time()-25

    async def _queue(self):
        while True:
            await self.wake.wait()
            self.wake.clear()
            while not self.closing:
                if self.prefs["mode"] == "later" and not self.force_queue and (self.app or not self._active()):
                    break
                row = self.db.execute("SELECT id FROM notes WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
                if not row:
                    self.force_queue = False
                    break
                nid = self.working = row[0]
                self.lib.update(nid, state="working")
                self.signal("working", nid)
                n = self.lib.row(nid)
                wav = self.lib.wav(nid)
                try:
                    title, parts, elapsed = await media.transcribe(self.models, wav, n, self.prefs["mode"] == "eco")
                    if self.lib.row(nid)["renamed"]:
                        title = self.lib.row(nid)["title"]
                    self.lib.update(nid, title=title, segments=json.dumps(parts, ensure_ascii=False),
                                    state="ready", error="", done_model=n["model"], elapsed=elapsed)
                    if not n["keep"]:
                        with contextlib.suppress(OSError):
                            wav.unlink(missing_ok=True)
                    self.signal("ready", nid, title=title)
                except asyncio.CancelledError:
                    self.lib.update(nid, state="queued")
                    raise
                except Exception as exc:
                    code = str(exc) if isinstance(exc, NoteError) else "whisper"
                    self.lib.update(nid, state="failed", error=code)
                    self.signal("failed", nid, error=code)
                finally:
                    self.working = None

    async def _download(self, model):
        try:
            await asyncio.to_thread(self.models.download, model)
            self.signal("downloaded")
        except Exception as exc:
            code = str(exc) if isinstance(exc, NoteError) else "network"
            self.signal("downloadFailed", error=code)
        finally:
            self.models.progress = None
            self.downloader = None

    async def _stop_player(self):
        player = self.player
        self.playing = self.player = None
        await media.terminate(player)

    async def _begin(self):
        if self.rec:
            raise NoteError("busy")
        if not self.models.present(self.prefs["model"]):
            raise NoteError("missing")
        if shutil.disk_usage(self.lib.folder).free < 128 * 1024**2:
            raise NoteError("space")
        await self._stop_player()
        nid = self.lib.start(self.app, self.game)
        rec = media.Recorder(self.lib.wav(nid))
        try:
            self.lib.folder_for(nid).mkdir(mode=0o700)
            await rec.open(self.prefs["mic"])
        except Exception as exc:
            await rec.close()
            self.lib.remove(nid)
            raise NoteError("mic") from exc
        self.rec, self.recording = rec, nid
        self.last_contact = time.time()
        if self.prefs["autoShot"] and self.app:
            self._take(0)
        self.signal("started", nid)
        return nid

    def _take(self, ms):
        if not self.rec or not self.app or self.app != self.lib.row(self.recording)["app"]:
            raise NoteError("noGame")
        if self.shots or len(self.lib.shots(self.recording)) >= 30:
            raise NoteError("shotBusy")
        task = asyncio.create_task(self._capture(self.recording, ms))
        self.shots.add(task)
        task.add_done_callback(self.shots.discard)

    async def _capture(self, nid, ms):
        sid = uuid.uuid4().hex
        path = self.lib.folder_for(nid) / (sid + ".png")
        try:
            await media.screenshot(path)
            self.db.execute("INSERT INTO shots VALUES (?,?,?)", (sid, nid, ms))
            self.signal("shot", nid, ms=ms)
        except Exception:
            path.unlink(missing_ok=True)
            self.signal("shotFailed", nid)

    async def _stop(self, interrupted=False):
        if not self.rec:
            raise NoteError("absent")
        nid, rec = self.recording, self.rec
        await rec.close()
        if self.shots:
            await asyncio.gather(*self.shots, return_exceptions=True)
        self.rec = self.recording = None
        if interrupted or rec.error or rec.ms < 350 or rec.peak < 35:
            code = "interrupted" if interrupted or rec.error else "silence"
            self.lib.update(nid, state="failed", duration=rec.ms, error=code)
            self.signal("failed", nid, error=code)
        else:
            self.lib.update(nid, state="queued", duration=rec.ms)
            self.signal("queued" if self.prefs["mode"] == "later" and self.app else "stopped", nid)
            self.wake.set()
        return nid

    def _game(self, data):
        app = str(data.get("app", ""))[:24]
        if app and not app.isdigit():
            raise NoteError("invalid")
        self.app = app
        self.game = str(data.get("game", ""))[:180] if app else ""
        self.last_contact = time.time()
        if not app:
            self.wake.set()

    async def handle(self, op, data):
        async with self.lock:
            if op in ("sync", "start", "shot", "stop"):
                self._game(data)
            if op in ("sync", "status"):
                return self.status()
            if op == "mics":
                return await media.microphones()
            if op == "set":
                key, value = data["key"], data["value"]
                if key == "mic" and value:
                    await media.resolve_mic(value)
                self.lib.setting(key, value)
                if key == "mode":
                    self.force_queue = False
                self.wake.set()
                return self.status()
            if op == "start":
                return await self._begin()
            if op == "stop":
                return await self._stop()
            if op == "shot":
                self._take(self.rec.ms if self.rec else 0)
                return
            if op == "run":
                self.force_queue = True
                self.wake.set()
                return
            if op == "download":
                if self.downloader:
                    raise NoteError("busy")
                key = data["key"]
                self.models.file(key)
                self.models.progress = dict(key=key, percent=0)
                self.models.cancel.clear()
                self.downloader = asyncio.create_task(self._download(key))
                return
            if op == "cancel":
                self.models.cancel.set()
                return
            if op == "uninstallModel":
                key = data["key"]
                if self.downloader or self.db.execute(
                    "SELECT 1 FROM notes WHERE model=? AND state IN ('working','recording','queued')", (key,)
                ).fetchone():
                    raise NoteError("busy")
                self.models.file(key).unlink(missing_ok=True)
                return
            if op == "list":
                return self.lib.page(data.get("app", ""), data.get("offset", 0))
            nid = data["id"]
            n = self.lib.row(nid)
            if op == "details":
                return self.lib.details(nid)
            if op == "preview":
                sid = data["shot"]
                if sid not in {s["id"] for s in self.lib.shots(nid)}:
                    raise NoteError("absent")
                return await media.preview(self.lib.folder_for(nid)/(sid+".png"), data.get("full"))
            if op == "rename":
                title = data["title"].strip()
                if not 1 <= len(title) <= 96:
                    raise NoteError("invalid")
                self.lib.update(nid, title=title, renamed=1)
            elif op == "pin":
                self.lib.update(nid, pinned=1-n["pinned"])
            elif op == "play":
                if self.rec:
                    raise NoteError("busy")
                if not self.lib.wav(nid).is_file():
                    raise NoteError("noAudio")
                same = self.playing == nid
                await self._stop_player()
                if not same:
                    self.player = await media.play(self.lib.wav(nid))
                    self.playing = nid
            elif op == "delete":
                if nid in (self.recording, self.working):
                    raise NoteError("busy")
                if self.playing == nid:
                    await self._stop_player()
                self.lib.remove(nid)
            elif op == "retry":
                if n["state"] not in ("ready", "failed"):
                    raise NoteError("busy")
                if not self.lib.wav(nid).is_file():
                    raise NoteError("noAudio")
                key = data.get("model", self.prefs["model"])
                if not self.models.present(key):
                    raise NoteError("missing")
                self.lib.update(nid, model=key, state="queued", error="", lang=self.prefs["language"],
                                prompt=self.prefs["vocabulary"], keep=self.prefs["keep"])
                self.wake.set()
            else:
                raise NoteError("invalid")

    async def close(self):
        self.closing = True
        self.models.cancel.set()
        for task in (self.guard, self.worker):
            if task:
                task.cancel()
        await asyncio.gather(*(t for t in (self.guard, self.worker) if t), return_exceptions=True)
        if self.rec:
            await self._stop(interrupted=True)
        await self._stop_player()
        if self.downloader:
            await self.downloader
        self.db.close()
