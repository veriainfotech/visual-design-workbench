#!/usr/bin/env python3
"""English-only check for this plugin repository. Python 3.9+, stdlib only.

Scans every UTF-8 text file in the working tree (tracked, untracked and
ignored), skipping .git and binary files, and flags any letter, combining mark
or digit that belongs to a non-Latin writing system (Arabic/Persian, Cyrillic,
CJK, Hebrew, Greek, Devanagari, and so on). File names are checked too.

English punctuation and symbols (dashes, curly quotes, arrows, emoji) are not
flagged. Text in another language that is written in the Latin alphabet cannot
be detected by script and still needs a human read.

Usage: python3 tests/check_english_only.py [directory]
Exit code: 0 if nothing was flagged, 1 if any text needs review.
"""
import os
import sys
import unicodedata
from pathlib import Path


def foreign(ch):
    if ord(ch) < 128:
        return False
    cat = unicodedata.category(ch)
    if cat[0] not in "LM" and cat != "Nd":
        return False
    name = unicodedata.name(ch, "UNNAMED")
    allowed = ("LATIN", "FULLWIDTH LATIN", "COMBINING", "VARIATION SELECTOR",
               "MODIFIER LETTER", "FEMININE ORDINAL", "MASCULINE ORDINAL", "MICRO SIGN")
    return not name.startswith(allowed)


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    scanned = skipped = flagged = 0
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__"))
        for name in sorted(files):
            path = Path(folder) / name
            rel = path.relative_to(root)
            if any(foreign(c) for c in str(rel)):
                flagged += 1
                print(f"REVIEW {rel}: non-Latin characters in the file name")
            if path.is_symlink():
                skipped += 1
                continue
            data = path.read_bytes()
            try:
                if b"\0" in data:
                    raise UnicodeDecodeError("utf-8", b"", 0, 1, "NUL")
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                skipped += 1
                continue
            scanned += 1
            for number, line in enumerate(text.splitlines(), 1):
                chars = sorted({c for c in line if foreign(c)})
                if chars:
                    flagged += 1
                    codes = ", ".join(f"U+{ord(c):04X}" for c in chars[:6])
                    print(f"REVIEW {rel}:{number}: {codes}  {line.strip()[:120]}")
    print(f"{scanned} text files scanned, {skipped} binary or linked files skipped, {flagged} item(s) flagged")
    sys.exit(1 if flagged else 0)


if __name__ == "__main__":
    main()
