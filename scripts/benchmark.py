#!/usr/bin/env python3
"""Measure a cold subprocess per clip, without opening a microphone."""
import argparse
import asyncio
import json
from pathlib import Path
import re
import resource
import sys
import tempfile
import wave
import shutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from media import transcribe
from models import Models, CATALOG


def compare(reference, text):
    ref, hyp = [re.findall(r"\w+", t.casefold()) for t in (reference, text)]
    if not ref:
        raise ValueError("Empty reference")
    row = list(range(len(hyp) + 1))
    for i, word in enumerate(ref):
        next_row = [i + 1]
        for j, candidate in enumerate(hyp):
            next_row.append(min(row[j + 1] + 1, next_row[-1] + 1,
                                row[j] + (word != candidate)))
        row = next_row
    return dict(words=len(ref), edits=row[-1], wer=round(100 * row[-1] / len(ref), 2))


async def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("--language", default="pl", choices=["pl", "en", "auto"])
    parser.add_argument("--model", default="large-v3-turbo", choices=CATALOG)
    parser.add_argument("--models", default=Path.home() / "homebrew/data/Dyktuj-Deck/models", type=Path)
    parser.add_argument("--reference", type=Path, help="UTF-8 text file for scoring")
    parser.add_argument("--eco", action="store_true")
    parser.add_argument("--prompt", default="")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "mic.wav"
        shutil.copyfile(args.wav, path)
        with wave.open(str(path)) as clip:
            length = clip.getnframes() / clip.getframerate()
        title, parts, elapsed = await transcribe(Models(args.models), path, {
            "lang": args.language, "model": args.model, "prompt": args.prompt}, args.eco)
        scores = compare(args.reference.read_text("utf-8"), " ".join(x["text"] for x in parts)) if args.reference else {}
        print(json.dumps(dict(**scores, model=args.model, threads=2 if args.eco else 4,
                              duration=round(length, 2), elapsed=elapsed,
                              peakMiB=round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024),
                              title=title, segments=parts), ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(run())
