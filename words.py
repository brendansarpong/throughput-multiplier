from configparser import ConfigParser
from pathlib import Path

TEXT = Path(__file__).with_name("text.ini")


def load(path=TEXT):
    parser = ConfigParser(interpolation=None)
    parser.read(path, encoding="utf-8-sig")
    return {key: value for section in parser.sections() for key, value in parser[section].items()}


words = load()


def t(key):
    return words.get(key) or f"[{key}]"
