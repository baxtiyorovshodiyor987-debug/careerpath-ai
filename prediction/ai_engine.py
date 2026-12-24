"""Recommendation engine: pure Python, no LLM.

A person is a Profile: three kinds of evidence, each with its own uncertainty.
  interests  RIASEC posterior (interests.py)      vs the profession's official O*NET Holland code
  abilities  8 dimensions, Gaussian posterior     vs our own estimate of the needed level
  skills     found in the CV                      vs the profession's skill list
Each comparison gives a utility in -1..1; `fit` mixes them, and a source with thin evidence gets a
small weight, so an empty profile scores 50 everywhere instead of a random leader.
Monte Carlo then asks how the ranking changes when everything we are unsure of is varied. Those
frequencies describe the ranking under this model; they are not chances of success in a career.
"""
import math
import random
from dataclasses import dataclass, field

from . import interests as R
from .skills import coverage

DIMENSIONS = ["Mantiq", "Matematika", "Texnika", "Ijodkorlik", "Muloqot", "Tadbirkorlik", "Jismoniy", "Diqqat"]
DIM = len(DIMENSIONS)
LEAGUES = [(900, "Olmos"), (800, "Oltin"), (600, "Kumush"), (0, "Bronza")]

ABILITY_MEAN, ABILITY_VAR = 5.0, 6.25
# Design assumptions, not fitted to data. Monte Carlo varies them by +-30% so the ranking's
# sensitivity to them is part of the reported uncertainty.
W_INTEREST, W_ABILITY, W_SKILL, W_PRIOR = 0.45, 0.30, 0.25, 0.05
OCC_NOISE = 0.10   # uncertainty of the profession data itself, in utility units
DRAWS = 300
TOP_K = 5


def validate_vector(v):
    if not isinstance(v, (list, tuple)) or len(v) != DIM:
        raise ValueError(f"Vektor {DIM} ta sondan iborat bo'lishi kerak.")
    out = [float(x) for x in v]
    if any(not 0 <= x <= 10 for x in out):  # also rejects NaN
        raise ValueError("Har bir qiymat 0..10 oralig'ida bo'lishi kerak.")
    return out


@dataclass
class Profile:
    interests: list = field(default_factory=lambda: [0.0] * 6)
    icov: list = field(default_factory=lambda: [r[:6] for r in R.prior()[1][:6]])
    abilities: list = field(default_factory=lambda: [ABILITY_MEAN] * DIM)
    avar: list = field(default_factory=lambda: [ABILITY_VAR] * DIM)
    skills: list = None  # None: no CV. []: a CV in which nothing was recognised.

    @property
    def interest_info(self):
        return max(0.0, 1 - sum(self.icov[i][i] for i in range(6)) / 6)

    @property
    def ability_info(self):
        return max(0.0, 1 - sum(self.avar) / DIM / ABILITY_VAR)

    @property
    def skill_info(self):
        return min(1.0, len(self.skills) / 5) if self.skills else 0.0

    @property
    def accuracy(self):
        """10..100: how much of the uncertainty the person's data has removed."""
        return round(10 + 90 * (0.5 * self.interest_info + 0.3 * self.ability_info + 0.2 * self.skill_info))

    def to_json(self):
        return {"interests": [round(x, 4) for x in self.interests], "icov": [[round(x, 5) for x in r] for r in self.icov],
                "abilities": self.abilities, "avar": [round(x, 3) for x in self.avar], "skills": self.skills}

    @classmethod
    def from_json(cls, d):
        return cls(**d) if d else cls()


def combine_abilities(evidence):
    """evidence: [(scores with None for 'says nothing', noise variance)] -> posterior mean and variance."""
    mean, var = [], []
    for d in range(DIM):
        prec, acc = 1 / ABILITY_VAR, ABILITY_MEAN / ABILITY_VAR
        for scores, noise in evidence:
            if scores[d] is not None:
                prec += 1 / noise
                acc += scores[d] / noise
        mean.append(round(acc / prec, 2))
        var.append(1 / prec)
    return mean, var


# --- matching -------------------------------------------------------------------------------------

def centred(v):
    m = sum(v) / len(v)
    return [x - m for x in v]


def holland_vector(code):
    v = [0.0] * 6
    for letter, x in zip(code, (1.0, 0.67, 0.4)):
        v[R.RIASEC.index(letter)] = x
    return v


class Target:
    """A profession prepared for fast repeated comparison."""

    def __init__(self, ideal_vector, holland="", required_skills=()):
        c = centred(holland_vector(holland)) if holland else [0.0] * 6
        n = math.sqrt(sum(x * x for x in c)) or 1.0
        self.interest = [x / n for x in c]
        self.has_interest = bool(holland)
        self.code = holland
        self.ideal = [float(x) for x in ideal_vector]
        c = centred(self.ideal)
        n = math.sqrt(sum(x * x for x in c)) or 1.0
        self.shape = [x / n for x in c]
        total = sum(self.ideal) or 1.0
        self.importance = [x / total for x in self.ideal]
        self.skills = list(required_skills)

    @classmethod
    def of(cls, p):
        return cls(p.ideal_vector, p.holland, p.required_skills)


def interest_utility(ci, ni, t):
    """Profile correlation. The constant keeps a nearly flat profile from looking like a strong match."""
    return sum(a * b for a, b in zip(ci, t.interest)) / (ni + 0.4)


def ability_utility(ab, ca, na, t):
    """Mostly shape, partly level: being below the needed level costs, being above it does not."""
    shape = sum(a * b for a, b in zip(ca, t.shape)) / (na + 1.5)
    short = sum(w * (i - a) for w, i, a in zip(t.importance, t.ideal, ab) if i > a)
    return 0.6 * shape + 0.4 * max(-1.0, 1 - short / 3.0)


def skill_utility(have, t):
    return 2 * math.sqrt(coverage(have, t.skills)) - 1


def weights(p):
    return (W_INTEREST * p.interest_info, W_ABILITY * p.ability_info, W_SKILL * p.skill_info)


def _norm(v):
    return math.sqrt(sum(x * x for x in v))


def utilities(p, t):
    ci, ca = centred(p.interests), centred(p.abilities)
    return (interest_utility(ci, _norm(ci), t) if t.has_interest else 0.0,
            ability_utility(p.abilities, ca, _norm(ca), t), skill_utility(p.skills or [], t))


def fit(p, t):
    w = weights(p)
    return sum(a * b for a, b in zip(w, utilities(p, t))) / (sum(w) + W_PRIOR)


def match_percentage(p, t):
    return round(50 + 50 * fit(p, t), 1)


def _cholesky(a):
    n = len(a)
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = a[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            low[i][j] = math.sqrt(max(s, 1e-9)) if i == j else s / low[j][j]
    return low


def simulate(p, targets, draws=DRAWS, seed=1):
    """For each target: share of draws ranked first, share in the top 5, and the 10-90% range of match."""
    rnd = random.Random(seed)  # fixed seed: the same profile always gives the same answer
    gauss = rnd.gauss
    low = _cholesky(p.icov)
    sd = [math.sqrt(v) for v in p.avar]
    base_w = weights(p)
    su = [skill_utility(p.skills or [], t) for t in targets]
    n = len(targets)
    first, top, vals = [0] * n, [0] * n, [[] for _ in range(n)]
    for _ in range(draws):
        z = [gauss(0, 1) for _ in range(6)]
        ci = centred([m + sum(low[i][k] * z[k] for k in range(i + 1)) for i, m in enumerate(p.interests)])
        ab = [min(10.0, max(0.0, m + s * gauss(0, 1))) for m, s in zip(p.abilities, sd)]
        ca = centred(ab)
        ni, na = _norm(ci), _norm(ca)
        w = [x * rnd.uniform(0.7, 1.3) for x in base_w]
        total = sum(w) + W_PRIOR
        scores = []
        for i, t in enumerate(targets):
            iu = interest_utility(ci, ni, t) if t.has_interest else 0.0
            f = (w[0] * iu + w[1] * ability_utility(ab, ca, na, t) + w[2] * su[i]) / total
            f += gauss(0, OCC_NOISE)
            scores.append(f)
            vals[i].append(f)
        order = sorted(range(n), key=scores.__getitem__, reverse=True)[:TOP_K]
        first[order[0]] += 1
        for i in order:
            top[i] += 1
    out = []
    for i in range(n):
        v = sorted(vals[i])
        lo, hi = v[int(draws * .1)], v[min(draws - 1, int(draws * .9))]
        out.append({"first": first[i] / draws, "top5": top[i] / draws,
                    "low": round(max(0, 50 + 50 * lo)), "high": round(min(100, 50 + 50 * hi))})
    return out


def settled(top5):
    """Stop asking once the current leaders keep their place in most simulated rankings."""
    return sum(top5) / len(top5) >= 0.6


def confidence(top5):
    return "yuqori" if top5 >= 0.7 else "o'rta" if top5 >= 0.35 else "past"


# --- explanations ---------------------------------------------------------------------------------

def skill_gap(abilities, ideal):
    return [round(max(0.0, i - s), 1) for s, i in zip(abilities, ideal)]


def known_gap(p, t):
    return [g if k else 0.0 for g, k in zip(skill_gap(p.abilities, t.ideal), known(p))]


def known(p):
    """Dimensions on which the person gave evidence; elsewhere the value is only the neutral start."""
    return [v < 0.95 * ABILITY_VAR for v in p.avar]


def upgrades(p, t, top=3):
    """Which measured ability, raised to the profession's level, raises the match most."""
    base = match_percentage(p, t)
    out = []
    for d, gap in enumerate(skill_gap(p.abilities, t.ideal)):
        if gap < 1 or not known(p)[d]:
            continue
        ab = list(p.abilities)
        ab[d] = t.ideal[d]
        gain = match_percentage(Profile(p.interests, p.icov, ab, p.avar, p.skills), t) - base
        if gain >= 0.1:
            out.append({"dimension": DIMENSIONS[d], "points": gap, "match_gain": round(gain, 1)})
    return sorted(out, key=lambda x: -x["match_gain"])[:top]


def months_to_learn(p, t, base_months):
    """Rough estimate: the from-zero duration, shortened by abilities and by skills already in the CV."""
    gap = sum(skill_gap(p.abilities, t.ideal)) / (sum(t.ideal) or 1)
    left = 1 - 0.8 * coverage(p.skills or [], t.skills)
    floor = base_months * 0.5 if base_months > 24 and left > 0.5 else 1  # licensed study cannot be skipped
    return max(1, round(max(floor, base_months * (0.5 + gap) * left)))


def points(match):
    return round(match * 10)


def league(pts):
    return next(name for floor, name in LEAGUES if pts >= floor)


def checksum(vector):
    return "-".join(str(int(round(x))) for x in vector)
