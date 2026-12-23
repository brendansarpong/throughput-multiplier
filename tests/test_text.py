import re
from pathlib import Path

import rules
from words import load

ROOT = Path(__file__).parent.parent


def test_every_key_in_the_pages_has_a_line():
    src = "".join(p.read_text() for p in ROOT.glob("templates/*.html"))
    used = set(re.findall(r"(?<![\w.])(?:t|who)\('([a-z_]+[a-z])'\)", src))
    assert used - set(load()) == set()


def test_every_rule_has_a_line():
    src = (ROOT / "rules.py").read_text()
    codes = set(re.findall(r'finding\("([a-z_]+)"', src)) | {code for code, _, _ in rules.BANNED}
    assert {"rule_" + c for c in codes} - set(load()) == set()
