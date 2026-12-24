"""Adaptive RIASEC interest test.

Model: answers (1..5, centred) = loading * interest + response bias + noise. Interests are a
6-dim Gaussian whose prior follows Holland's hexagon (neighbouring types correlate), so one
answer also informs its neighbours. Each answer is an exact Kalman update.
The items are our own wording, NOT the O*NET Interest Profiler, and are not yet validated on real people.
"""
import json
from pathlib import Path

RIASEC = "RIASEC"
NAMES = {"R": ("Amaliy", "Практический", "Realistic"), "I": ("Tadqiqotchi", "Исследователь", "Investigative"),
         "A": ("Ijodkor", "Творческий", "Artistic"), "S": ("Ijtimoiy", "Социальный", "Social"),
         "E": ("Tashabbuskor", "Предприимчивый", "Enterprising"), "C": ("Tartibli", "Системный", "Conventional")}
HEX = [1.0, 0.35, 0.1, -0.05]  # prior correlation by distance on the hexagon
NOISE = 0.8       # answer noise variance
BIAS_VAR = 0.25   # tendency to agree with everything; separable because 2 of 5 items per type are reversed
MIN_ITEMS, MAX_ITEMS = 12, 21  # simulated accuracy stops improving after about 21
ITEMS = json.loads((Path(__file__).parent / "data" / "interest_items.json").read_text(encoding="utf-8"))
BY_ID = {i["id"]: i for i in ITEMS}


def prior():
    cov = [[HEX[min((i - j) % 6, (j - i) % 6)] for j in range(6)] + [0.0] for i in range(6)]
    return [0.0] * 7, cov + [[0.0] * 6 + [BIAS_VAR]]


def loading(item):
    h = [0.0] * 6 + [1.0]
    h[RIASEC.index(item["dim"])] = float(item["key"])
    for d, w in item["also"].items():
        h[RIASEC.index(d)] = w * item["key"]
    return h


H = {i["id"]: loading(i) for i in ITEMS}


def _gain(cov, h):
    ph = [sum(row[k] * h[k] for k in range(7)) for row in cov]
    return ph, sum(ph[k] * h[k] for k in range(7)) + NOISE


def update(mean, cov, h, y):
    ph, s = _gain(cov, h)
    err = y - sum(a * b for a, b in zip(mean, h))
    mean = [m + p / s * err for m, p in zip(mean, ph)]
    cov = [[cov[i][j] - ph[i] * ph[j] / s for j in range(7)] for i in range(7)]
    return mean, cov


def validate(answers):
    if not isinstance(answers, dict):
        raise ValueError("Javoblar {savol_id: 1..5} ko'rinishida bo'lishi kerak.")
    for k, v in answers.items():
        if k not in BY_ID:
            raise ValueError(f"Noma'lum savol: {k}")
        if isinstance(v, bool) or v not in (1, 2, 3, 4, 5):
            raise ValueError("Har bir javob 1..5 oralig'idagi butun son bo'lishi kerak.")
    return answers


def quality(answers, mean):
    """'ok', 'noisy' (answers contradict each other) or 'same' (one button all the way).

    Two limits, chosen on simulated people: the size of the contradictions, and their share of the person's
    own spread, so that people who like to answer only 1 and 5 are not taken for random clickers.
    Catches about half of random clicking; the rates are printed by `manage.py evaluate_engine`."""
    if len(answers) >= 8 and len(set(answers.values())) == 1:
        return "same"
    if len(answers) >= 15:
        n, avg = len(answers), sum(answers.values()) / len(answers)
        rss = sum((v - 3 - sum(a * b for a, b in zip(mean, H[k]))) ** 2 for k, v in answers.items()) / n
        if rss > 1.18 and rss > 0.6 * sum((v - avg) ** 2 for v in answers.values()) / n:
            return "noisy"
    return "ok"


def posterior(answers):
    """Returns (mean[6], cov[6][6], quality). Doubtful answers are trusted less, not hidden."""
    mean, cov = prior()
    for k, v in answers.items():
        mean, cov = update(mean, cov, H[k], v - 3)
    q = quality(answers, mean)
    trust = {"ok": 1.0, "noisy": 0.5, "same": 0.0}[q]
    if trust < 1:
        base = prior()[1]
        mean = [m * trust for m in mean]
        cov = [[trust * c + (1 - trust) * b for c, b in zip(x, y)] for x, y in zip(cov, base)]
    return mean[:6], [r[:6] for r in cov[:6]], q


def next_item(answers, contrasts=()):
    """Balanced start (one agree- and one reverse-keyed item per type), then the item that most reduces
    uncertainty: half over all six types, so early leaders cannot lock the test in, half over
    `contrasts`, the interest differences between the currently leading professions."""
    left = [i for i in ITEMS if i["id"] not in answers]
    if not left:
        return None
    n = len(answers)
    if n < MIN_ITEMS:
        seen = {(BY_ID[k]["dim"], BY_ID[k]["key"]) for k in answers}
        for key in (1, -1):
            for d in "RSIEAC":  # opposite types alternate
                if (d, key) not in seen:
                    pick = next((i for i in left if i["dim"] == d and i["key"] == key), None)
                    if pick:
                        return pick
    mean, cov = prior()
    for k in answers:
        _, cov = update(mean, cov, H[k], 0)
    best, best_score = None, -1.0
    total = sum(cov[i][i] for i in range(6))
    cvar = sum(sum(c[i] * cov[i][j] * c[j] for i in range(6) for j in range(6)) for c in contrasts) or 1.0
    for it in left:
        ph, s = _gain(cov, H[it["id"]])
        broad = sum(p * p for p in ph[:6]) / s / total
        sharp = sum(sum(c[i] * ph[i] for i in range(6)) ** 2 for c in contrasts) / s / cvar
        if broad + sharp > best_score:
            best, best_score = it, broad + sharp
    return best


def item_text(item, lang="uz"):
    return {"id": item["id"], "text": item.get(lang) or item["uz"]}
