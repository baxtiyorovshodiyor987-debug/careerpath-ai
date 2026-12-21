"""Data sources. Each turns raw, consented input into per-dimension evidence (0..10 or None).

Only the computed scores are stored, never raw usage data.
"""
from .ai_engine import DIM

IQ = [
    ("2, 6, 12, 20, 30, ... keyingi son?", ["40", "42", "36"], 1, 1),
    ("Barcha mushuklar hayvon. Ba'zi hayvonlar oq. Demak:", ["Barcha mushuklar oq", "Ba'zi mushuklar oq bo'lishi mumkin", "Mushuk oq emas"], 1, 0),
    ("Soat 3:15 da strelkalar orasidagi burchak?", ["0°", "7.5°", "15°"], 1, 1),
    ("Qaysi so'z ortiqcha: olma, nok, sabzi, o'rik", ["olma", "sabzi", "o'rik"], 1, 0),
    ("x=3; 3 marta x=x*2. x = ?", ["9", "24", "18"], 1, 2),
    ("A>B, C>A. Eng kichigi?", ["A", "B", "C"], 1, 0),
]
INTERESTS = [
    ("Kod yozib, biror narsa ishga tushirish", [0, 2, 6, 0, 0, 0, 0, 1]),
    ("Rasm chizish, dizayn qilish", [0, 0, 0, 6, 0, 0, 0, 0]),
    ("Odamlar bilan gaplashish, jamoa", [0, 0, 0, 0, 6, 1, 0, 0]),
    ("Pul topish, savdo qilish", [0, 1, 0, 0, 2, 6, 0, 0]),
    ("Sport, harakat", [0, 0, 0, 0, 1, 0, 6, 1]),
    ("Masala va jumboq yechish", [5, 4, 1, 0, 0, 0, 0, 2]),
    ("Odamlarga yordam berish, davolash", [0, 0, 0, 0, 4, 0, 1, 3]),
    ("Video, blog, kontent", [0, 0, 2, 4, 3, 2, 0, 0]),
    ("Raqamlar, jadval, hisob", [2, 5, 0, 0, 0, 1, 0, 3]),
    ("Bir ishga soatlab berilish", [1, 0, 0, 0, 0, 0, 0, 6]),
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


def score_interests(data):
    vals = _list(data, len(INTERESTS), 0, 1, allow_none=True)
    return weighted(INTERESTS, [10 if v == 1 else 2 if v == 0 else 5 for v in vals]), {}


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


# key: (title, description, weight, accuracy %, xp, scorer)
SOURCES = {
    "iq": ("Mini IQ testi", "6 savol, 3 daqiqa", 1.0, 25, 120, score_iq),
    "interests": ("Qiziqishlar", "Yoqadi yoki yo'q", 0.6, 15, 60, score_interests),
    "apps": ("Ilovalar vaqti", "Telefonda qayerda ko'p vaqt", 0.7, 15, 80, score_apps),
    "fitness": ("Sport gadjeti", "Qadam, mashg'ulot, uyqu", 0.8, 15, 80, score_fitness),
    "grades": ("Baholar", "Maktab yoki OTM", 0.5, 10, 40, score_grades),
}


def public_config():
    return {
        "sources": [{"key": k, "title": t, "description": d, "accuracy": a, "xp": x}
                    for k, (t, d, _, a, x, _) in SOURCES.items()],
        "iq": [{"question": q, "options": o} for q, o, _, _ in IQ],
        "interests": [t for t, _ in INTERESTS],
        "apps": [t for t, _ in APPS],
        "grades": [t for t, _ in GRADES],
        "fitness": [{"label": t, "min": lo, "max": hi} for t, lo, hi in FITNESS],
    }


def combine(evidence):
    """evidence: list of (scores, weight). Prior of 5 with weight 0.3 for unknown dimensions."""
    out = []
    for d in range(DIM):
        v, w = 5 * 0.3, 0.3
        for scores, weight in evidence:
            if scores[d] is not None:
                v += scores[d] * weight
                w += weight
        out.append(round(v / w, 1))
    return out


def accuracy(keys):
    acc = 10 + sum(SOURCES[k][3] for k in keys if k in SOURCES)
    return min(100, acc + (10 if set(SOURCES) <= set(keys) else 0))
