"""Profile, map and card computations shared by views, companies and commands."""
from . import ai_engine as E
from . import sources as S
from .models import Profession, SkillRecord


def professions():
    return list(Profession.objects.all().order_by("id"))


def student_profile(student):
    rows = list(student.sources.all())
    keys = [r.source for r in rows]
    vector = S.combine([(r.scores, S.SOURCES[r.source][2]) for r in rows if r.source in S.SOURCES])
    acc = S.accuracy(keys)
    xp = sum(S.SOURCES[k][4] for k in keys if k in S.SOURCES)
    nxt = next((k for k in S.SOURCES if k not in keys), None)
    extra = {r.source: r.extra for r in rows}
    return {"vector": vector, "accuracy": acc, "xp": xp, "level": 1 + xp // 100, "connected": keys,
            "next_source": nxt, "iq_estimate": extra.get("iq", {}).get("iq_estimate")}


def career_map(vector, accuracy, profs=None):
    profs = profs or professions()
    ideals = [p.ideal_vector for p in profs]
    probs = E.probabilities(vector, ideals, accuracy)
    items = []
    for p, pr in zip(profs, probs):
        m = E.match_percentage(vector, p.ideal_vector)
        items.append({"id": p.id, "title": p.title, "category": p.category, "probability": round(pr, 2),
                      "match": m, "points": E.points(m),
                      # 0 = centre of the map, 1 = outer edge
                      "distance": round(min(1.0, (100 - m) / 80), 3)})
    items.sort(key=lambda x: -x["probability"])
    fields = {}
    for it in items:
        fields[it["category"]] = round(fields.get(it["category"], 0) + it["probability"], 2)
    return items, dict(sorted(fields.items(), key=lambda kv: -kv[1]))


def snapshot(student, semester=None):
    prof = student_profile(student)
    items, _ = career_map(prof["vector"], prof["accuracy"])
    top = Profession.objects.get(id=items[0]["id"])
    last = student.records.last()
    return SkillRecord.objects.create(student=student, vector=prof["vector"], accuracy=prof["accuracy"],
                                      semester=semester or (last.semester if last else student.current_course * 2 - 1),
                                      top_profession=top, top_match=items[0]["match"])


def latest_vectors():
    """Latest snapshot per student: {student_id: (vector, profile)}."""
    out = {}
    for r in SkillRecord.objects.select_related("student").order_by("created_at"):
        if len(r.vector) == E.DIM:
            out[r.student_id] = (r.vector, r.student)
    return out


def leaderboard(profession, limit=10):
    rows = [(E.points(E.match_percentage(v, profession.ideal_vector)), s) for v, s in latest_vectors().values()]
    rows.sort(key=lambda t: -t[0])
    return rows[:limit] if limit else rows


def profession_card(profession, vector, accuracy, student=None):
    profs = professions()
    ideals = [p.ideal_vector for p in profs]
    idx = next(i for i, p in enumerate(profs) if p.id == profession.id)
    m = E.match_percentage(vector, profession.ideal_vector)
    pts = E.points(m)
    everyone = [p for p, _ in leaderboard(profession, limit=None)]
    below = sum(1 for p in everyone if p < pts)
    percentile = round(below / len(everyone) * 100) if everyone else None
    board = [{"name": (s.full_name or "Foydalanuvchi").split()[0], "points": p, "me": bool(student and s.id == student.id)}
             for p, s in leaderboard(profession)]
    return {
        "id": profession.id, "title": profession.title, "category": profession.category,
        "description": profession.description, "skills": profession.skills, "course_url": profession.course_url,
        "salary": {"min": profession.salary_min, "max": profession.salary_max, "unit": "mln so'm/oy"},
        "probability": round(E.probabilities(vector, ideals, accuracy)[idx], 2), "match": m,
        "months_to_learn": E.months_to_learn(vector, profession.ideal_vector, profession.learn_months),
        "gap": dict(zip(E.DIMENSIONS, E.skill_gap(vector, profession.ideal_vector))),
        "upgrades": E.upgrades(vector, ideals, idx, accuracy),
        "points": pts, "league": E.league(pts), "percentile": percentile, "ranked_users": len(everyone),
        "top10": percentile is not None and percentile >= 90 and len(everyone) >= 10,
        "leaderboard": board,
    }
