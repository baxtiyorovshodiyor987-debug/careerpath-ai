"""Local recommendation engine: pure Python, no LLM, runs in microseconds."""
import math

DIM = 5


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

    Raw cosine of all-positive vectors is always ~0.7-1.0, so every profession looked
    like a 85% match. Centring spreads the scores. Falls back to raw cosine when a
    vector is flat (e.g. all 5s). This is a similarity score, not a probability.
    """
    ms, mi = sum(student) / DIM, sum(ideal) / DIM
    cs, ci = [x - ms for x in student], [x - mi for x in ideal]
    if not any(cs) or not any(ci):
        return round(calculate_cosine_similarity(student, ideal) * 100, 1)
    return round((calculate_cosine_similarity(cs, ci) + 1) / 2 * 100, 1)


def skill_gap(student, ideal):
    """Points the student still needs per dimension (only positive gaps)."""
    return [round(max(0.0, i - s), 1) for s, i in zip(student, ideal)]


def predict_best_professions(vector, professions, top_n=3):
    """professions: iterable of objects with .ideal_vector. Returns [(profession, pct, gap)]."""
    vector = validate_vector(vector)
    if sum(vector) < 1:
        raise NotEnoughData("Ma'lumot yetarli emas: ko'rsatkichlarni kiriting.")
    scored = [(p, match_percentage(vector, p.ideal_vector), skill_gap(vector, p.ideal_vector)) for p in professions]
    scored.sort(key=lambda t: (-t[1], sum(t[2])))
    return scored[:top_n]


def checksum(vector):
    """Cache key: vectors rounded to whole numbers share one roadmap."""
    return "-".join(str(int(round(x))) for x in vector)
