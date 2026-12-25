"""Private JSON-lines channel with Decky. No listening socket or network service."""
import asyncio
import fcntl
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from models import NoteError
from service import Service


def send(data):
    print(json.dumps(data, ensure_ascii=True, separators=(",", ":")), flush=True)


async def main():
    os.umask(0o077)
    root = Path(os.environ["DECKY_PLUGIN_RUNTIME_DIR"])
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    lock = (root / ".lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    engine = Service(root, lambda event: send({"event": event}))
    engine.start()
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader(limit=128 * 1024)
    transport, _ = await loop.connect_read_pipe(lambda: asyncio.StreamReaderProtocol(reader), sys.stdin.buffer)
    try:
        while line := await reader.readline():
            msg = json.loads(line)
            reply = {"seq": msg["seq"]}
            try:
                reply["data"] = await engine.handle(msg["op"], msg["args"])
            except NoteError as exc:
                reply["error"] = str(exc)
            except Exception:
                traceback.print_exc(file=sys.stderr)
                reply["error"] = "system"
            send(reply)
    finally:
        transport.close()
        await engine.close()
        lock.close()


if __name__ == "__main__":
    asyncio.run(main())
