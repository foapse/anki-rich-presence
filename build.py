"""Package the add-on as anki_rich_presence.ankiaddon (for AnkiWeb or sharing)."""

import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
SRC = ROOT / "anki_rich_presence"
OUT = ROOT / "anki_rich_presence.ankiaddon"
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = {"meta.json"}  # Anki stores the user's own config there

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
    for path in sorted(SRC.rglob("*")):
        if path.is_dir() or path.name in SKIP_FILES or SKIP_DIRS & set(path.parts):
            continue
        zf.write(path, path.relative_to(SRC).as_posix())
        print("added", path.relative_to(SRC).as_posix())

print(f"-> {OUT}")
