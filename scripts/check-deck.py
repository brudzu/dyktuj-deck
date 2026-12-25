#!/usr/bin/env python3
"""Exercise the actual bridge on SteamOS using a temporary PipeWire test source."""
import argparse
import asyncio
import logging
import os
from pathlib import Path
import sys
import tempfile
import types

ROOT = Path(os.getenv("DYKTUJ_TEST_ROOT", Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0, str(ROOT))
sys.path.insert(1, str(ROOT / "backend"))
events = []


async def emit(key, event):
    assert key == "dyktuj"
    if event["kind"] != "level":
        print(event, flush=True)
        events.append(event)


sys.modules["decky"] = types.SimpleNamespace(emit=emit, logger=logging.getLogger("test"))
from main import Plugin
import media


async def test(d, args):
    folder = Path(d)
    shot = folder / "test.png"
    if args.check_shot:
        # Never display, copy to the repo or retain an on-screen test frame.
        try:
            await media.screenshot(shot)
            assert (await media.preview(shot, False)).startswith("data:image/jpeg;base64,")
            print("Gamescope + thumbnail OK", shot.stat().st_size, flush=True)
        finally:
            shot.unlink(missing_ok=True)
    (folder/"models").symlink_to(args.models.resolve(), target_is_directory=True)
    os.environ.update(DECKY_USER_HOME=str(Path.home()), DECKY_PLUGIN_DIR=str(ROOT),
                      DECKY_PLUGIN_RUNTIME_DIR=d)
    name = "dyktuj_test_" + str(os.getpid())
    sink, source = name+"_out", name+"_in"
    props = " node.virtual=true node.autoconnect=false priority.session=1 "
    loopback = await asyncio.create_subprocess_exec("/usr/bin/pw-loopback", "-n", name,
        "-i", f"media.class=Audio/Sink node.name={sink}" + props,
        "-o", f"media.class=Audio/Source node.name={source}" + props,
        stdin=media.NULL, env=media.audio_env())
    plug = Plugin()

    async def call(op, **kw):
        msg = await plug.request(op, kw)
        if "error" in msg:
            raise RuntimeError(f"{op}: {msg['error']}")
        return msg.get("data")

    try:
        await plug._main()
        await asyncio.sleep(.8)
        mics = await call("mics")
        if source not in {m["key"] for m in mics}:
            raise RuntimeError("No virtual source. Aborting before capture")
        for key, value in [("mic", source), ("language", args.language), ("autoShot", False),
                           ("model", args.model), ("mode", "later")]:
            await call("set", key=key, value=value)
        game = dict(app="333", game="Dyktuj QA")
        await call("sync", **game)
        nid = await call("start", **game)
        await media.output("/usr/bin/pw-play", "--target", sink, str(args.wav), timeout=19)
        await asyncio.sleep(.25)
        print("Recording", (await call("status"))["ms"], "ms", flush=True)
        await call("stop", **game)
        assert (await call("status"))["queued"] == 1
        await call("sync", app="", game="")
        for _ in range(120):
            await asyncio.sleep(1)
            note = await call("details", id=nid)
            if note["state"] in ("failed", "ready"):
                break
        print(note, flush=True)
        assert note["state"] == "ready" and note["segments"] and note["audio"]
        assert any(e["kind"] == "ready" for e in events)
        await call("rename", id=nid, title="Próba")
        await call("pin", id=nid)
        row = (await call("list", app="333"))["items"][0]
        assert row["pinned"] and row["title"] == "Próba"
        await call("delete", id=nid)
        assert not (await call("list"))["items"]
        print("Bridge, virtual input, WAV, queue, local Whisper, library and deletion OK")
    finally:
        await plug._unload()
        await media.terminate(loopback)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wav", type=Path)
    p.add_argument("--check-shot", action="store_true", help="Temporarily capture one gamescope frame")
    p.add_argument("--model", default="large-v3-turbo-q5_0")
    p.add_argument("--models", default=Path.home()/"homebrew/data/Dyktuj-Deck/models", type=Path)
    p.add_argument("--language", default="pl")
    with tempfile.TemporaryDirectory() as temp:
        asyncio.run(test(temp, p.parse_args()))
