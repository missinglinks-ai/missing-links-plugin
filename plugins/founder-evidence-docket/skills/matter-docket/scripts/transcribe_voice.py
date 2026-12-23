#!/usr/bin/env python3
"""OPTIONAL. Transcribe voice notes on your own computer with a local speech model, resumably.

Usage:
  python transcribe_voice.py AUDIO_DIR LANGUAGE_CODE [--model NAME_OR_FOLDER] [--cpu] [--out FILE]

Needs the faster-whisper package and a model already downloaded to this computer. This helper never
installs anything and never goes on the network (it runs with downloads switched off). If the package
or the model is absent it says so and exits 2; you can paste a transcript instead and the skill works
the same way.

Rules learned the hard way: force the language (automatic detection mislabels short notes); one run
that resumes where it stopped (it skips notes already in the output file) instead of several
variants; the transcript is graded inferred until a person who knows the language checks it.

Output: appends to AUDIO_DIR/transcripts.md (or --out), one block per note:
  === <file>  (<seconds>s, forced <lang>) ===
Exit codes: 0 ok; 2 dependency, model or folder missing.
"""
import argparse
import importlib.util
import os
import re
import sys

AUDIO = (".ogg", ".opus", ".m4a", ".mp3", ".aac", ".wav", ".amr")
HEADER = re.compile(r"^=== (.+?)  \(")


def done_names(lines):
    """File names already transcribed: the text between '=== ' and the two spaces before '('.
    Names with spaces are kept whole, so a resumed run never transcribes them again."""
    return {m.group(1) for m in (HEADER.match(ln) for ln in lines) if m}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio_dir")
    ap.add_argument("language")
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--cpu", action="store_true", help="run on the processor (slow) instead of a graphics card")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.audio_dir):
        print(f"Audio folder not found: {a.audio_dir}", file=sys.stderr)
        return 2
    try:
        found = importlib.util.find_spec("faster_whisper") is not None
    except (ImportError, ValueError):
        found = False
    if not found:
        print("The optional speech model package (faster-whisper) is not installed on this computer. "
              "Nothing was installed. Paste a transcript instead, or install it yourself and run again.",
              file=sys.stderr)
        return 2
    os.environ["HF_HUB_OFFLINE"] = "1"  # never download: a missing model is an exit 2, not a network call
    from faster_whisper import WhisperModel
    try:
        m = WhisperModel(a.model, device="cpu" if a.cpu else "cuda",
                         compute_type="int8" if a.cpu else "float16", local_files_only=True)
    except Exception as exc:  # model not on disk, or no graphics card
        print(f"The speech model could not be loaded from this computer ({exc}). Nothing was downloaded. "
              "Try --cpu, or paste a transcript instead.", file=sys.stderr)
        return 2
    out = a.out or os.path.join(a.audio_dir, "transcripts.md")
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    done = set()
    if os.path.exists(out):
        with open(out, encoding="utf-8") as fh:
            done = done_names(fh)
    todo = sorted(x for x in os.listdir(a.audio_dir) if x.lower().endswith(AUDIO) and x not in done)
    with open(out, "a", encoding="utf-8", newline="\n") as fh:
        for f in todo:
            segs, info = m.transcribe(os.path.join(a.audio_dir, f), language=a.language, beam_size=5, vad_filter=True)
            text = " ".join(s.text.strip() for s in segs).strip()
            fh.write("\n=== %s  (%.0fs, forced %s) ===\n%s\n" % (f, info.duration, a.language, text or "(no speech detected)"))
            fh.flush()
    print(f"{len(todo)} transcribed, {len(done)} already done; output {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
