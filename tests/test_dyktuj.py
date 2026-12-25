import asyncio
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, AsyncMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import media
from models import CATALOG, Models, NoteError
from notes import Library, parse_transcript
from service import Service

GAME = {"app": "11", "game": "Północny szlak"}
MODEL = "large-v3-turbo"


class Response(io.BytesIO):
    url = "https://huggingface.co/test"
    status = 200


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_title_and_timestamps(self):
        title, chunks = parse_transcript({"transcription": [
            {"text":" Tytuł, Klucz do wieży. Treść, powrót.", "offsets":{"from":0}},
            {"text":" Zapisz.", "offsets":{"from":1390}}]}, "pl")
        self.assertEqual(title, "Klucz do wieży")
        self.assertEqual(chunks[1], {"ms":1390, "text":"Zapisz."})
        self.assertIn("Tytuł", chunks[0]["text"])
        with self.assertRaisesRegex(NoteError, "silence"):
            parse_transcript({"transcription":[]}, "pl")

    def test_preferences_and_queue_survive_reload(self):
        lib = Library(self.root)
        lib.setting("mode", "later")
        lib.setting("recordKey", "L4")
        with self.assertRaisesRegex(NoteError, "duplicate"):
            lib.setting("shotKey","L4")
        for key,value in [("model","../fake"), ("mic","output.monitor"), ("mic","x; foo"), ("hold",1)]:
            with self.assertRaises(NoteError):
                lib.setting(key,value)
        a,b = lib.start("1","test"), lib.start("2","test")
        lib.update(a, state="working")
        lib.db.close()
        lib = Library(self.root)
        self.addCleanup(lib.db.close)
        self.assertEqual(lib.prefs["recordKey"], "L4")
        self.assertEqual(lib.row(a)["state"], "queued")
        self.assertEqual(lib.row(b)["error"], "interrupted")
        self.assertEqual(lib.page("1",0)["total"], 1)

    def test_download_integrity_and_atomic_replacement(self):
        models = Models(self.root/"models")
        good = b"abc"
        with patch.dict(CATALOG, {MODEL: ("test",len(good),hashlib.sha256(good).hexdigest())}):
            with patch("urllib.request.urlopen", return_value=Response(good)):
                models.download(MODEL)
            self.assertEqual(models.checked(MODEL).read_bytes(), good)
            with patch("urllib.request.urlopen", return_value=Response(b"bad")):
                with self.assertRaisesRegex(NoteError, "checksum"):
                    models.download(MODEL)
            self.assertEqual(models.file(MODEL).read_bytes(), good)
            self.assertFalse(any(models.path.glob("*.part")))
            models.file(MODEL).write_bytes(b"bad")
            with self.assertRaisesRegex(NoteError, "checksum"):
                models.checked(MODEL)

    def test_pagination_and_order(self):
        lib = Library(self.root)
        self.addCleanup(lib.db.close)
        ids = [lib.start("a","A") for _ in range(10)]
        lib.update(ids[0], pinned=1)
        self.assertEqual(lib.page("",0)["items"][0]["id"], ids[0])
        self.assertEqual(len(lib.page("",32)["items"]), 2)
        with self.assertRaises(NoteError):
            lib.folder_for("../../foo")


class FakeRecorder:
    def __init__(self,path):
        self.path=path
        self.error=""
        self.ms=10000
        self.peak=2000
        self.level=35

    async def open(self,key):
        self.path.write_bytes(b"test")

    async def close(self):
        pass


class Workflow(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.events=[]
        self.s = Service(Path(tmp.name),self.events.append)
        self.addAsyncCleanup(self.s.close)
        self.s.start()
        self.op=self.s.handle
        self.s.models.present=lambda k: k in CATALOG
        self.enterContext(patch("media.Recorder",FakeRecorder))
        self.recognize=self.enterContext(patch("media.transcribe",new_callable=AsyncMock))
        self.recognize.return_value=("Wieża",[{"ms":0,"text":"Wieża niedostępna."}],1.1)

    async def wait(self,nid,state="ready"):
        for _ in range(100):
            if self.s.lib.row(nid)["state"]==state:
                return self.s.lib.details(nid)
            await asyncio.sleep(.01)
        self.fail(self.events)

    async def test_complete_note_and_cleanup(self):
        async def take(p): p.write_bytes(b"image")
        with patch("media.screenshot",take):
            nid=await self.op("start",GAME)
            await asyncio.sleep(.01)
            await self.op("shot",GAME)
            await self.op("stop",GAME)
        n=await self.wait(nid)
        self.assertEqual(n["app"], GAME["app"])
        self.assertEqual([x["ms"] for x in n["shots"]],[0,10000])
        self.assertTrue(n["audio"])
        await self.op("rename",dict(id=nid,title="Nowa nazwa"))
        await self.op("pin",dict(id=nid))
        await self.op("set",dict(key="keep",value=False))
        await self.op("retry",dict(id=nid,model="small"))
        n=await self.wait(nid)
        self.assertEqual((n["title"],n["done_model"],n["pinned"]), ("Nowa nazwa","small",1))
        self.assertFalse(n["audio"])
        with self.assertRaisesRegex(NoteError,"noAudio"):
            await self.op("retry",dict(id=nid))
        await self.op("delete",dict(id=nid))
        self.assertFalse(self.s.lib.folder_for(nid).exists())
        self.assertEqual(self.s.db.execute("SELECT COUNT(*) FROM shots").fetchone()[0],0)

    async def test_after_game_and_failed_transcript(self):
        await self.op("set",dict(key="mode",value="later"))
        await self.op("set",dict(key="keep",value=False))
        self.recognize.side_effect=NoteError("whisper")
        with patch("media.screenshot", side_effect=OSError):
            nid=await self.op("start",GAME)
            with self.assertRaisesRegex(NoteError,"busy"):
                await self.op("delete",dict(id=nid))
            await self.op("stop",GAME)
        await asyncio.sleep(.02)
        self.recognize.assert_not_called()
        self.assertIn("shotFailed", [e["kind"] for e in self.events])
        await self.op("sync",{})
        n=await self.wait(nid,"failed")
        self.assertTrue(n["audio"])
        self.assertEqual(n["error"],"whisper")
        self.recognize.side_effect=None
        await self.op("retry",dict(id=nid))
        self.assertFalse((await self.wait(nid))["audio"])

    async def test_new_note_during_transcription(self):
        release=asyncio.Event()
        async def slow(*args):
            await release.wait()
            return ("T",[],.5)
        self.recognize.side_effect=slow
        nid=await self.op("start",{})
        await self.op("stop",{})
        await self.wait(nid,"working")
        with self.assertRaisesRegex(NoteError,"busy"):
            await self.op("uninstallModel",dict(key=MODEL))
        next_id=await self.op("start",{})
        self.assertNotEqual(nid,next_id)
        await self.op("stop",{})
        release.set()
        await self.wait(next_id)
        self.assertEqual(self.recognize.await_count,2)

    async def test_closed_mic_does_not_create_note(self):
        with patch.object(FakeRecorder,"open",side_effect=OSError):
            with self.assertRaisesRegex(NoteError,"mic"):
                await self.op("start",{})
        self.assertEqual((await self.op("list",{}))["total"],0)

    async def test_no_sound(self):
        nid=await self.op("start",{})
        self.s.rec.peak=0
        await self.op("stop",{})
        self.assertEqual(self.s.lib.row(nid)["error"],"silence")
        self.recognize.assert_not_called()

    async def test_abandoned_recording(self):
        nid=await self.op("start",{})
        self.s.last_contact=0
        await self.wait(nid,"failed")
        self.assertIsNone(self.s.rec)
        self.assertEqual(self.s.lib.row(nid)["error"],"interrupted")

    async def test_no_monitor_default(self):
        with patch("media.output",return_value=b"game.monitor"), patch("media.microphones", return_value=[]):
            with self.assertRaisesRegex(NoteError,"mic"):
                await media.resolve_mic("")
