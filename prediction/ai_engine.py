"""Local recommendation engine: pure Python, no LLM, runs in microseconds."""
import math

DIMENSIONS = ["Mantiq", "Matematika", "Texnika", "Ijodkorlik", "Muloqot", "Tadbirkorlik", "Jismoniy", "Diqqat"]
DIM = len(DIMENSIONS)
LEAGUES = [(900, "Olmos"), (800, "Oltin"), (600, "Kumush"), (0, "Bronza")]


class NotEnoughData(ValueError):
    pass


def validate_vector(v):
    if not isinstance(v, (list, tuple)) or len(v) != DIM:
        raise ValueError(f"Vektor {DIM} ta sondan iborat bo'lishi kerak.")
    out = [float(x) for x in v]
    if any(x < 0 or x > 10 for x in out):
        raise ValueError("Har bir qiymat 0..10 oralig'ida bo'lishi kerak.")
    return out


def calculate_cosine_similarity(a, b):
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0 or nb == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def match_percentage(student, ideal):
    """Cosine on mean-centred vectors (compares skill *shape*), mapped to 0..100.

    Raw cosine of all-positive vectors is always ~0.7-1.0, so centring spreads the
    scores. Falls back to raw cosine when a vector is flat. Not a probability.
    """
    n = len(student)
    ms, mi = sum(student) / n, sum(ideal) / n
    cs, ci = [x - ms for x in student], [x - mi for x in ideal]
    if not any(cs) or not any(ci):
        return round(calculate_cosine_similarity(student, ideal) * 100, 1)
    return round((calculate_cosine_similarity(cs, ci) + 1) / 2 * 100, 1)


def skill_gap(student, ideal):
    return [round(max(0.0, i - s), 1) for s, i in zip(student, ideal)]


def probabilities(vector, ideals, accuracy=100):
    """Softmax over match scores. More data (accuracy) -> lower temperature -> sharper."""
    t = 9 - accuracy / 20
    ex = [math.exp(match_percentage(vector, v) / t) for v in ideals]
    z = sum(ex)
    return [e / z * 100 for e in ex]


def upgrades(vector, ideals, index, accuracy, top=3):
    """Which dimension, raised to the profession's level, raises its probability most."""
    base = probabilities(vector, ideals, accuracy)[index]
    out = []
    for d, gap in enumerate(skill_gap(vector, ideals[index])):
        if gap < 1:
            continue
        v = list(vector)
        v[d] = ideals[index][d]
        gain = probabilities(v, ideals, accuracy)[index] - base
        if gain >= 0.1:
            out.append({"dimension": DIMENSIONS[d], "points": gap, "probability_gain": round(gain, 1)})
    return sorted(out, key=lambda x: -x["probability_gain"])[:top]


def months_to_learn(vector, ideal, base_months):
    ratio = sum(skill_gap(vector, ideal)) / (sum(ideal) or 1)
    return max(2, round(base_months * ratio + (base_months * 0.5 if base_months > 24 else 1)))


def points(match):
    return round(match * 10)


def league(pts):
    return next(name for floor, name in LEAGUES if pts >= floor)


def predict_best_professions(vector, professions, top_n=3):
    vector = validate_vector(vector)
    if sum(vector) < 1:
        raise NotEnoughData("Ma'lumot yetarli emas: ko'rsatkichlarni kiriting.")
    scored = [(p, match_percentage(vector, p.ideal_vector), skill_gap(vector, p.ideal_vector)) for p in professions]
    scored.sort(key=lambda t: (-t[1], sum(t[2])))
    return scored[:top_n]


def checksum(vector):
    return "-".join(str(int(round(x))) for x in vector)
