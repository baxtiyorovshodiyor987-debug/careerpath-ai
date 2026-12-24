"""Data sources. Each turns raw, consented input into per-dimension evidence (0..10 or None).

Only the computed scores are stored, never raw usage data.
"""
from . import interests as R
from . import skills as K
from .ai_engine import DIM, Profile, combine_abilities

IQ = [
    ("2, 6, 12, 20, 30, ... keyingi son?", ["40", "42", "36"], 1, 1),
    ("Barcha mushuklar hayvon. Ba'zi hayvonlar oq. Demak:", ["Barcha mushuklar oq", "Ba'zi mushuklar oq bo'lishi mumkin", "Mushuk oq emas"], 1, 0),
    ("Soat 3:15 da strelkalar orasidagi burchak?", ["0°", "7.5°", "15°"], 1, 1),
    ("Qaysi so'z ortiqcha: olma, nok, sabzi, o'rik", ["olma", "sabzi", "o'rik"], 1, 0),
    ("x=3; 3 marta x=x*2. x = ?", ["9", "24", "18"], 1, 2),
    ("A>B, C>A. Eng kichigi?", ["A", "B", "C"], 1, 0),
]
APPS = [
    ("Kod va IDE", [3, 1, 6, 0, 0, 0, 0, 1]),
    ("Dizayn ilovalari", [0, 0, 1, 6, 0, 0, 0, 0]),
    ("Ijtimoiy tarmoq", [0, 0, 0, 1, 5, 1, 0, -2]),
    ("O'yinlar", [2, 0, 1, 0, 0, 0, 0, -1]),
    ("Ta'lim va kitob", [2, 2, 0, 0, 0, 0, 0, 4]),
    ("Ofis, Excel, biznes", [0, 3, 0, 0, 1, 4, 0, 1]),
]
GRADES = [
    ("Matematika", [2, 6, 0, 0, 0, 0, 0, 1]),
    ("Informatika", [2, 1, 6, 0, 0, 0, 0, 0]),
    ("Ona tili va adabiyot", [0, 0, 0, 3, 5, 0, 0, 0]),
    ("Fizika va biologiya", [3, 2, 1, 0, 0, 0, 0, 2]),
    ("Jismoniy tarbiya", [0, 0, 0, 0, 0, 0, 6, 1]),
]
FITNESS = [("Kunlik qadam (ming)", 0, 30), ("Mashg'ulot kunlari / hafta", 0, 7), ("Uyqu muntazamligi (0-10)", 0, 10)]


def clamp(x):
    return max(0.0, min(10.0, x))


def weighted(items, values):
    v, c = [0.0] * DIM, [0.0] * DIM
    for (_, m), val in zip(items, values):
        for d, k in enumerate(m):
            if k:
                v[d] += k * val
                c[d] += abs(k)
    return [round(clamp(v[d] / c[d]), 2) if c[d] else None for d in range(DIM)]


def _list(data, n, lo, hi, allow_none=False):
    if not isinstance(data, list) or len(data) != n:
        raise ValueError(f"{n} ta qiymat kerak.")
    out = []
    for x in data:
        if x is None and allow_none:
            out.append(None)
            continue
        if not isinstance(x, (int, float)) or not lo <= x <= hi:
            raise ValueError(f"Qiymatlar {lo}..{hi} oralig'ida bo'lishi kerak.")
        out.append(x)
    return out


def score_iq(data):
    ans = _list(data, len(IQ), 0, 2, allow_none=True)
    right, total = [0, 0, 0], [0, 0, 0]
    for a, (_, _, correct, d) in zip(ans, IQ):
        total[d] += 1
        right[d] += a == correct
    allr = sum(right) / len(IQ)
    e = [None] * DIM
    for d in range(3):
        e[d] = round(2 + 8 * right[d] / total[d], 2)
    e[7] = round(3 + 7 * allr, 2)
    return e, {"correct": sum(right), "iq_estimate": 85 + sum(right) * 7}


def score_riasec(data):
    """data: {item_id: 1..5} from the adaptive test. Only the posterior is kept, not the answers."""
    R.validate(data)
    if len(data) < R.MIN_ITEMS:
        raise ValueError(f"Kamida {R.MIN_ITEMS} ta savolga javob bering.")
    mean, cov, q = R.posterior(data)
    return [None] * DIM, {"interests": mean, "icov": cov, "answered": len(data), "quality": q}


def score_cv(data):
    """data: {"text": "..."} or {"skills": [...]} after the person corrected the list. The text is not kept."""
    if not isinstance(data, dict):
        raise ValueError("text yoki skills kerak.")
    if "skills" in data:
        found = data["skills"]
        if not isinstance(found, list) or not all(isinstance(x, str) and x in K.IDS for x in found):
            raise ValueError("Ko'nikmalar ro'yxati noto'g'ri.")
        found = [i for i in K.NAMES if i in set(found)]
    else:
        found = K.extract(data.get("text"))
    return [None] * DIM, {"skills": found}


def score_apps(data):
    hours = _list(data, len(APPS), 0, 24)
    return weighted(APPS, [clamp(2 + h * 2.2) for h in hours]), {}


def score_fitness(data):
    steps, days, sleep = _list(data, 3, 0, 30)
    if days > 7 or sleep > 10:
        raise ValueError("Mashg'ulot kunlari 0..7, uyqu 0..10.")
    e = [None] * DIM
    e[6], e[7] = round(clamp(steps / 1.6 + days * 0.8), 2), round(clamp(sleep), 2)
    return e, {}


def score_grades(data):
    return weighted(GRADES, [(g - 2) / 3 * 10 for g in _list(data, len(GRADES), 2, 5)]), {}


# key: (title, description, noise variance, xp, scorer). The noise says how much we trust the source as a
# measure of ability: a short test and grades tell more than hours spent in an app. Assumed, not measured.
SOURCES = {
    "riasec": ("Qiziqishlar testi", "12-21 savol, javobingizga moslashadi", None, 100, score_riasec),
    "iq": ("Mini mantiq testi", "6 savol, 3 daqiqa", 4.0, 120, score_iq),
    "cv": ("CV va ko'nikmalar", "Ish tajribangiz yoki ko'nikmalaringiz matni", None, 80, score_cv),
    "grades": ("Baholar", "Maktab yoki OTM", 4.0, 40, score_grades),
    "fitness": ("Sport gadjeti", "Qadam, mashg'ulot, uyqu", 6.0, 80, score_fitness),
    "apps": ("Ilovalar vaqti", "Telefonda qayerda ko'p vaqt", 14.0, 80, score_apps),
}


def build_profile(rows):
    """rows: [(source key, scores, extra, age in years)]. Older evidence counts less."""
    p, evidence = Profile(), []
    for key, scores, extra, age in rows:
        if key not in SOURCES:
            continue
        noise = SOURCES[key][2]
        if noise:
            evidence.append((scores, noise * (1 + max(0.0, age))))
        elif key == "riasec":
            p.interests, p.icov = extra["interests"], extra["icov"]
        elif key == "cv":
            p.skills = extra["skills"]
    p.abilities, p.avar = combine_abilities(evidence)
    return p


def _gain(key):
    """Accuracy points a source adds to an empty profile, using a typical input."""
    if key == "riasec":
        extra = score_riasec({i["id"]: 3 + i["key"] for i in R.ITEMS[:R.MAX_ITEMS]})[1]
        row = (key, [None] * DIM, extra, 0)
    elif key == "cv":
        row = (key, [None] * DIM, {"skills": list(K.NAMES)[:5]}, 0)
    else:
        items = {"iq": [q[2] for q in IQ], "apps": [1] * len(APPS), "grades": [4] * len(GRADES), "fitness": [6, 2, 6]}
        row = (key, SOURCES[key][4](items[key])[0], {}, 0)
    return build_profile([row]).accuracy - Profile().accuracy


GAIN = {k: _gain(k) for k in SOURCES}


def public_config():
    return {
        "sources": [{"key": k, "title": t, "description": d, "accuracy": GAIN[k], "xp": x}
                    for k, (t, d, _, x, _) in SOURCES.items()],
        "iq": [{"question": q, "options": o} for q, o, _, _ in IQ],
        "apps": [t for t, _ in APPS],
        "grades": [t for t, _ in GRADES],
        "fitness": [{"label": t, "min": lo, "max": hi} for t, lo, hi in FITNESS],
        "skills": [{"id": i, "uz": n[0], "ru": n[1], "en": n[2]} for i, n in K.NAMES.items()],
    }
