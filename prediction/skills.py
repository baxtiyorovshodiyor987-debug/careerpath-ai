"""Finds skills in free CV text (Uzbek, Russian, English). The text itself is never stored."""
import json
import re
from pathlib import Path

MAX_CHARS = 20000
SKILLS = json.loads((Path(__file__).parent / "data" / "skills.json").read_text(encoding="utf-8"))
IDS = {s["id"] for s in SKILLS}
NAMES = {s["id"]: (s["uz"], s["ru"], s["en"]) for s in SKILLS}


def _pattern(alias):
    tail = r"\w*" if alias.endswith("*") else ""
    words = [re.escape(w.rstrip("*")) + (r"\w*" if w.endswith("*") else "") for w in alias.split()]
    return r"\s+".join(words) if len(words) > 1 else re.escape(alias.rstrip("*")) + tail


RX = [(s["id"], re.compile(r"(?<!\w)(?:" + "|".join(_pattern(a) for a in s["aliases"]) + r")(?!\w)")) for s in SKILLS]
NEGATED = re.compile(r"(bilmayman|tajribam yo'q|не знаю|не умею|без опыта|нет опыта|no experience|don't know|do not know)")


def normalise(text):
    return re.sub("[\u02bb\u02bc\u2018\u2019`\u00b4]", "'", text.lower().replace("ё", "е"))


def extract(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("CV matni bo'sh.")
    if len(text) > MAX_CHARS:
        raise ValueError(f"CV matni {MAX_CHARS} belgidan oshmasin.")
    # "Python bilmayman" must not count as knowing Python
    parts = [p for p in re.split(r"[\n;,!?]|\.\s", normalise(text)) if not NEGATED.search(p)]
    clean = "\n".join(parts)
    return [i for i, rx in RX if rx.search(clean)]


def coverage(have, required):
    """Weighted share of required skills; the list is ordered, earlier skills weigh more."""
    if not required:
        return 0.0
    w = [3, 3, 2, 2, 1, 1][:len(required)]
    return sum(x for x, s in zip(w, required) if s in have) / sum(w)
