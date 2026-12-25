"""Persistent per-recording metadata. Filenames never come from user titles."""
import json
import re
import sqlite3
import time
import uuid
from pathlib import Path

from models import CATALOG, NoteError

KEYS = ("L4", "R4", "L5", "R5", "off")
OPTIONS = {
    "language": ("pl", "en", "auto"), "ui": ("pl", "en"),
    "model": tuple(CATALOG), "mode": ("normal", "eco", "later"),
    "recordKey": KEYS, "shotKey": ("R4", "L4", "L5", "R5", "off"),
    "autoShot": (True, False), "keep": (True, False), "indicator": (True, False),
    "sound": (False, True), "hold": (True, False),
}
DEFAULTS = {k: v[0] for k, v in OPTIONS.items()} | {"vocabulary": "", "mic": ""}
# Require an explicit selection on first use to avoid activating the mic on
# an existing back-button binding just because a plugin was installed.
DEFAULTS["recordKey"] = "off"


def parse_transcript(result, lang):
    parts = []
    for seg in result["transcription"]:
        text = seg["text"].strip()
        if text and text not in {"[BLANK_AUDIO]", "[NO_SPEECH]"}:
            parts.append(dict(ms=max(0, int(seg["offsets"]["from"])), text=text))
    if not parts:
        raise NoteError("silence")
    spoken = " ".join(p["text"] for p in parts)
    # A dictated title is optional. Preserve the original transcript verbatim.
    match = re.match(r"^(?:tytuł|title)\b[\s.,:–-]*(.{1,95}?)\s*[\s.,:–-]+\b(?:treść|body)\b",
                     spoken, re.I)
    title = match[1] if match else re.split(r"[.!?]\s", spoken, maxsplit=1)[0]
    if len(title) > 60:
        title = title[:58].rsplit(" ", 1)[0] + "…"
    title = title.strip(" .,:-–") or ("Notatka" if lang == "pl" else "Note")
    return title, parts


class Library:
    def __init__(self, root: Path):
        self.folder = root / "notes"
        self.folder.mkdir(exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(root / "notes.sqlite", isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
          PRAGMA foreign_keys=ON;
          CREATE TABLE IF NOT EXISTS prefs (name TEXT PRIMARY KEY, value TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS notes (
            id TEXT PRIMARY KEY, created INTEGER NOT NULL, app TEXT NOT NULL, game TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '', renamed INTEGER NOT NULL DEFAULT 0,
            pinned INTEGER NOT NULL DEFAULT 0, duration INTEGER NOT NULL DEFAULT 0,
            state TEXT NOT NULL, error TEXT NOT NULL DEFAULT '', segments TEXT NOT NULL DEFAULT '[]',
            model TEXT NOT NULL, lang TEXT NOT NULL, prompt TEXT NOT NULL, keep INTEGER NOT NULL,
            done_model TEXT NOT NULL DEFAULT '', elapsed REAL NOT NULL DEFAULT 0
          );
          CREATE TABLE IF NOT EXISTS shots (
            id TEXT PRIMARY KEY, note TEXT REFERENCES notes(id) ON DELETE CASCADE, ms INTEGER NOT NULL
          );
          UPDATE notes SET state='queued' WHERE state='working';
          UPDATE notes SET state='failed',error='interrupted' WHERE state='recording';
        """)
        self.prefs = DEFAULTS | {r["name"]: json.loads(r["value"]) for r in self.db.execute("SELECT * FROM prefs")}

    def setting(self, key, value):
        if key in OPTIONS:
            if value not in OPTIONS[key] or type(value) is not type(DEFAULTS[key]):
                raise NoteError("invalid")
        elif key == "vocabulary":
            if not isinstance(value, str) or len(value) > 320 or "\0" in value:
                raise NoteError("invalid")
        elif key == "mic":
            if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9._:+-]{0,255}", value) or value.endswith(".monitor"):
                raise NoteError("invalid")
        else:
            raise NoteError("invalid")
        if key in ("recordKey", "shotKey") and value != "off":
            other = "shotKey" if key == "recordKey" else "recordKey"
            if self.prefs[other] == value:
                raise NoteError("duplicate")
        self.db.execute("INSERT OR REPLACE INTO prefs VALUES (?,?)", (key, json.dumps(value)))
        self.prefs[key] = value

    def start(self, app, game):
        nid = uuid.uuid4().hex
        p = self.prefs
        self.db.execute("""INSERT INTO notes(id,created,app,game,state,model,lang,prompt,keep)
            VALUES(?,?,?,?,'recording',?,?,?,?)""",
            (nid, int(time.time()*1000), app, game, p["model"], p["language"], p["vocabulary"], p["keep"]))
        return nid

    def row(self, nid):
        row = self.db.execute("SELECT * FROM notes WHERE id=?", (nid,)).fetchone()
        if row is None:
            raise NoteError("absent")
        return dict(row)

    def update(self, nid, **fields):
        names = ",".join(k+"=?" for k in fields)
        self.db.execute(f"UPDATE notes SET {names} WHERE id=?", (*fields.values(), nid))

    def folder_for(self, nid):
        if not re.fullmatch("[0-9a-f]{32}", nid):
            raise NoteError("invalid")
        return self.folder / nid

    def wav(self, nid):
        return self.folder_for(nid) / "mic.wav"

    def shots(self, nid):
        return [dict(r) for r in self.db.execute("SELECT id,ms FROM shots WHERE note=? ORDER BY ms", (nid,))]

    def details(self, nid):
        n = self.row(nid)
        n.pop("prompt")
        n["segments"] = json.loads(n["segments"])
        n["shots"] = self.shots(nid)
        n["audio"] = self.wav(nid).is_file()
        return n

    def page(self, app, offset):
        where = " WHERE n.app=?" if app else ""
        args = (app,) if app else ()
        count = self.db.execute("SELECT COUNT(*) FROM notes n"+where, args).fetchone()[0]
        offset = min(max(0, int(offset)), max(0, (count-1)//8 * 8))
        data = self.db.execute("""SELECT id,app,game,created,title,pinned,duration,state,error,
            (SELECT COUNT(*) FROM shots WHERE note=n.id) AS images FROM notes n""" + where +
            " ORDER BY pinned DESC, created DESC, id LIMIT 8 OFFSET ?", (*args,offset))
        return dict(total=count, offset=offset, items=[dict(row) for row in data])

    def remove(self, nid):
        import shutil
        self.row(nid)
        folder = self.folder_for(nid)
        if folder.exists():
            shutil.rmtree(folder)
        self.db.execute("DELETE FROM notes WHERE id=?", (nid,))
