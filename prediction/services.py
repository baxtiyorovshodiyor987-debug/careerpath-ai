"""Profile, map and card computations shared by views, companies and commands."""
from django.utils import timezone

from . import ai_engine as E
from . import interests as R
from . import skills as K
from . import sources as S
from .models import Profession, SkillRecord


def professions():
    return list(Profession.objects.all().order_by("id"))


def load_profile(student):
    now = timezone.now()
    rows = list(student.sources.all())
    profile = S.build_profile([(r.source, r.scores, r.extra, (now - r.consent_at).days / 365) for r in rows])
    return profile, rows


def interest_summary(p):
    """RIASEC as 0-100 with type names; None until the test is taken."""
    if p.interest_info <= 0.01:
        return None
    order = sorted(range(6), key=lambda i: -p.interests[i])
    return {"code": "".join(R.RIASEC[i] for i in order[:3]),
            "scores": [{"type": R.RIASEC[i], "name": R.NAMES[R.RIASEC[i]][0],
                        "score": round(max(0, min(100, 50 + 25 * p.interests[i])))} for i in order]}


def skill_names(ids, lang=0):
    return [K.NAMES[i][lang] for i in ids if i in K.NAMES]


def student_profile(student):
    p, rows = load_profile(student)
    keys = [r.source for r in rows if r.source in S.SOURCES]
    extra = {r.source: r.extra for r in rows}
    xp = sum(S.SOURCES[k][3] for k in keys)
    todo = [k for k in S.SOURCES if k not in keys]
    return {"vector": [round(x, 1) for x in p.abilities], "known": E.known(p), "accuracy": p.accuracy, "xp": xp, "level": 1 + xp // 100,
            "connected": keys, "next_source": max(todo, key=S.GAIN.get) if todo else None,
            "iq_estimate": extra.get("iq", {}).get("iq_estimate"), "interests": interest_summary(p),
            "answer_quality": extra.get("riasec", {}).get("quality"),
            "skills": skill_names(p.skills or []), "skill_ids": p.skills or []}


def career_map(p, profs=None):
    profs = profs or professions()
    targets = [E.Target.of(x) for x in profs]
    items = []
    for prof, t, sim in zip(profs, targets, E.simulate(p, targets)):
        m = E.match_percentage(p, t)
        items.append({"id": prof.id, "title": prof.title, "title_ru": prof.title_ru, "title_en": prof.title_en,
                      "category": prof.category, "match": m, "low": min(sim["low"], round(m)), "high": max(sim["high"], round(m)),
                      # share of simulated rankings: first place, and top five
                      "probability": round(sim["first"] * 100, 2), "top5": round(sim["top5"] * 100),
                      "confidence": E.confidence(sim["top5"]), "points": E.points(m),
                      # 0 = centre of the map, 1 = outer edge
                      "distance": round(min(1.0, (100 - m) / 80), 3),
                      "months": E.months_to_learn(p, t, prof.learn_months),
                      "coverage": round(K.coverage(p.skills or [], t.skills) * 100),
                      "missing": [s for s in t.skills if s not in (p.skills or [])]})
    items.sort(key=lambda x: (-x["match"], -x["top5"]))
    fields = {}
    for it in items:
        fields[it["category"]] = round(fields.get(it["category"], 0) + it["probability"], 2)
    return items, dict(sorted(fields.items(), key=lambda kv: -kv[1]))


def explore(items, n=2):
    """Best professions outside the fields already in the top five, so one field does not close the view."""
    seen, out = {x["category"] for x in items[:E.TOP_K]}, []
    for x in items[E.TOP_K:]:
        if x["category"] not in seen:
            seen.add(x["category"])
            out.append(x)
        if len(out) == n:
            break
    return out


def snapshot(student, semester=None):
    p, _ = load_profile(student)
    profs = professions()
    match, _, top = max((E.match_percentage(p, E.Target.of(x)), -x.id, x) for x in profs)
    last = student.records.last()
    return SkillRecord.objects.create(student=student, vector=p.abilities, profile=p.to_json(), accuracy=p.accuracy,
                                      semester=semester or (last.semester if last else student.current_course * 2 - 1),
                                      top_profession=top, top_match=match)


def latest_profiles():
    """Latest snapshot per student: {student_id: (Profile, student)}."""
    out = {}
    for r in SkillRecord.objects.select_related("student").order_by("created_at"):
        if r.profile:
            out[r.student_id] = (E.Profile.from_json(r.profile), r.student)
    return out


def leaderboard(profession, limit=10):
    t = E.Target.of(profession)
    rows = [(E.points(E.match_percentage(p, t)), s) for p, s in latest_profiles().values()]
    rows.sort(key=lambda x: -x[0])
    return rows[:limit] if limit else rows


def reasons(p, t):
    """Plain-language reasons, only from evidence the person actually gave."""
    wi, wa, ws = E.weights(p)
    ui, ua, us = E.utilities(p, t)
    parts, why = {}, []
    if wi > 0.01:
        parts["interests"] = round(50 + 50 * ui)
        shared = [R.NAMES[c][0] for c in t.code if p.interests[R.RIASEC.index(c)] > 0.3]
        why.append(f"Qiziqishlaringiz mos: {', '.join(shared)}." if shared and ui > 0.2
                   else "Qiziqishlaringiz bu kasbga hozircha kam mos." if ui < 0 else "Qiziqishlaringiz qisman mos.")
    if wa > 0.01:
        parts["abilities"] = round(50 + 50 * ua)
        strong = [d for d, a, i in zip(E.DIMENSIONS, p.abilities, t.ideal) if i >= 7 and a >= i - 1 and a >= 6]
        if strong:
            why.append(f"Kuchli tomoningiz: {', '.join(strong)}.")
    if ws > 0.01:
        parts["skills"] = round(50 + 50 * us)
        have = [s for s in t.skills if s in p.skills]
        if have:
            why.append(f"CV'da bor: {', '.join(skill_names(have))}.")
    return parts, why


def reason_codes(p, t):
    """The same reasons as data, so the app can phrase them in the person's language."""
    wi, wa, ws = E.weights(p)
    ui = E.utilities(p, t)[0]
    shared = [c for c in t.code if p.interests[R.RIASEC.index(c)] > 0.3]
    level = "match" if shared and ui > 0.2 else "low" if ui < 0 else "partial"
    return {"interest": level if wi > 0.01 else None, "types": shared if wi > 0.01 and level == "match" else [],
            "abilities": [d for d, (a, i) in enumerate(zip(p.abilities, t.ideal))
                          if wa > 0.01 and i >= 7 and a >= i - 1 and a >= 6],
            "skills": [s for s in t.skills if s in p.skills] if ws > 0.01 else []}


def profession_card(profession, student, p=None):
    p = p or load_profile(student)[0]
    items, _ = career_map(p)
    row = next(x for x in items if x["id"] == profession.id)
    t = E.Target.of(profession)
    everyone = leaderboard(profession, limit=None)
    pts = row["points"]
    below = sum(1 for x, _ in everyone if x < pts)
    percentile = round(below / len(everyone) * 100) if everyone else None
    board = [{"name": (s.full_name or "Foydalanuvchi").split()[0], "points": x, "me": bool(student and s.id == student.id)}
             for x, s in everyone[:10]]
    parts, why = reasons(p, t)
    missing = [s for s in t.skills if s not in (p.skills or [])]
    return {
        **row, "description": profession.description, "skills": profession.skills or ", ".join(skill_names(t.skills)),
        "course_url": profession.course_url, "job_zone": profession.job_zone, "holland": profession.holland,
        "salary": {"min": profession.salary_min, "max": profession.salary_max, "unit": "mln so'm/oy"},
        "parts": parts, "why": why, "reasons": reason_codes(p, t), "missing_skills": skill_names(missing),
        "months_to_learn": E.months_to_learn(p, t, profession.learn_months),
        "gap": dict(zip(E.DIMENSIONS, E.known_gap(p, t))),
        "abilities_known": any(E.known(p)), "upgrades": E.upgrades(p, t),
        "league": E.league(pts), "percentile": percentile, "ranked_users": len(everyone),
        "top10": percentile is not None and percentile >= 90 and len(everyone) >= 10,
        "leaderboard": board,
    }
