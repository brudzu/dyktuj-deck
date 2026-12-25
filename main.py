"""Decky API v1 bridge. Keep distro modules and lib paths out of Decky's Python."""
import asyncio
import json
import os
from pathlib import Path

import decky


class Plugin:
    def __init__(self):
        self._process = None
        self._reader = None
        self._lock = asyncio.Lock()
        self._pending = {}
        self._seq = 0
        self._closing = False

    async def _main(self):
        await self._ensure()

    async def _ensure(self):
        async with self._lock:
            if self._closing:
                raise RuntimeError("Plugin unloading")
            if self._process and self._process.returncode is None:
                return
            if self._reader:
                await self._reader
            plugin = Path(os.environ["DECKY_PLUGIN_DIR"])
            # PyInstaller's LD_LIBRARY_PATH is incompatible with the SteamOS Python.
            env = dict(PATH="/usr/bin:/bin", HOME=os.environ["DECKY_USER_HOME"],
                       LANG="C.UTF-8", XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}",
                       DECKY_PLUGIN_RUNTIME_DIR=os.environ["DECKY_PLUGIN_RUNTIME_DIR"])
            if os.environ.get("GAMESCOPE_WAYLAND_DISPLAY"):
                env["GAMESCOPE_WAYLAND_DISPLAY"] = os.environ["GAMESCOPE_WAYLAND_DISPLAY"]
            self._process = await asyncio.create_subprocess_exec(
                "/usr/bin/python3", "-I", "-B", "-u", str(plugin / "backend/worker.py"),
                env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                limit=4 * 1024 * 1024, start_new_session=True)
            self._reader = asyncio.create_task(self._read(self._process))

    async def _read(self, process):
        try:
            while line := await process.stdout.readline():
                msg = json.loads(line)
                if "event" in msg:
                    try:
                        await decky.emit("dyktuj", msg["event"])
                    except Exception:
                        decky.logger.warning("Could not send Dyktuj event")
                else:
                    future = self._pending.get(msg["seq"])
                    if future and not future.done():
                        future.set_result(msg)
        except Exception:
            decky.logger.exception("Dyktuj worker I/O")
        finally:
            process.stdin.close()
            for future in self._pending.values():
                if not future.done():
                    future.set_result({"error": "system"})

    async def request(self, op: str, args: dict):
        await self._ensure()
        self._seq += 1
        seq = self._seq
        payload = json.dumps({"seq": seq, "op": op, "args": args}).encode() + b"\n"
        if len(payload) > 32768:
            return {"error": "invalid"}
        future = asyncio.get_running_loop().create_future()
        self._pending[seq] = future
        try:
            self._process.stdin.write(payload)
            await self._process.stdin.drain()
            return await asyncio.wait_for(future, 22)
        finally:
            self._pending.pop(seq, None)

    async def _unload(self):
        self._closing = True
        if not self._process:
            return
        self._process.stdin.close()
        try:
            await asyncio.wait_for(self._process.wait(), 9)
        except asyncio.TimeoutError:
            # The worker owns an isolated session, including capture and inference.
            try:
                os.killpg(self._process.pid, 9)
            except ProcessLookupError:
                pass
            await self._process.wait()
        await self._reader
