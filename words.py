import csv
from pathlib import Path

SHEET = Path(__file__).with_name("copy_sheet.csv")


def load(path=SHEET):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    rows = csv.DictReader(text.splitlines(keepends=True))
    return {r["key"]: (r.get("your_text") or "").strip() for r in rows}


words = load()


def t(key):
    return words.get(key) or f"[{key}]"
