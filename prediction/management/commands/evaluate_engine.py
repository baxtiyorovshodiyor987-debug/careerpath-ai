"""Checks the engine on simulated people. This tests the mathematics, not real careers.

persona    a person is generated from one profession (its Holland code, ability levels and some of its
           skills, plus heavy noise); the engine should find that profession again. The generator does
           not use the engine's fit formula or its answer model.
calibrated the true top five comes from the engine's own formula with everything known. Tests whether
           "top5 = 80%" really means 80%.
other      the true top five comes from a different theory of fit (distance, not correlation), to see
           how far the confidence can be trusted when our formula is wrong.
"""
import math
import random

from django.core.management.base import BaseCommand

from prediction import ai_engine as E
from prediction import interests as R
from prediction import services
from prediction import sources as S


def old_score(vector, ideal):
    """The previous engine: cosine of mean-centred ability vectors."""
    a, b = E.centred(vector), E.centred(ideal)
    na, nb = E._norm(a), E._norm(b)
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def answer(rnd, theta, item, bias, noise, lapse):
    if rnd.random() < lapse:
        return rnd.randint(1, 5)
    z = item["key"] * theta[R.RIASEC.index(item["dim"])]
    z += sum(item["key"] * w * theta[R.RIASEC.index(d)] for d, w in item["also"].items())
    return max(1, min(5, round(3 + z + bias + rnd.gauss(0, noise))))


def take_test(rnd, theta, targets, bias, noise, lapse, length=None):
    """length=None: adaptive stop as in the API. Otherwise exactly that many random items."""
    ans = {}
    if length:
        for it in rnd.sample(R.ITEMS, length):
            ans[it["id"]] = answer(rnd, theta, it, bias, noise, lapse)
        return ans
    while len(ans) < R.MAX_ITEMS:
        contrasts = []
        if len(ans) >= R.MIN_ITEMS:
            p = E.Profile()
            p.interests, p.icov, _ = R.posterior(ans)
            sims = E.simulate(p, targets, draws=60)
            lead = sorted(range(len(targets)), key=lambda i: -E.fit(p, targets[i]))[:8]
            if E.settled([sims[i]["top5"] for i in lead[:E.TOP_K]]):
                break
            contrasts = [[a - b for a, b in zip(targets[lead[0]].interest, targets[j].interest)] for j in lead[1:]]
        it = R.next_item(ans, contrasts)
        ans[it["id"]] = answer(rnd, theta, it, bias, noise, lapse)
    return ans


def observe_abilities(rnd, truth, noise=2.0):
    return E.combine_abilities([([max(0, min(10, a + rnd.gauss(0, noise))) for a in truth], 4.0)])


def ranks(scores):
    return sorted(range(len(scores)), key=scores.__getitem__, reverse=True)


class Command(BaseCommand):
    help = "Simulated-user evaluation of the recommendation engine"

    def add_arguments(self, parser):
        parser.add_argument("--people", type=int, default=400)
        parser.add_argument("--seed", type=int, default=11)
        parser.add_argument("--only", choices=["persona", "calibrated", "other", "careless"], help="run one part")

    def handle(self, people, seed, only=None, **opts):
        profs = services.professions()
        targets = [E.Target.of(p) for p in profs]
        cats = [p.category for p in profs]
        self.stdout.write(f"{len(profs)} professions, {people} simulated people per test\n")
        if only in (None, "persona"):
            self.persona(people, seed, targets, cats)
        for name in ("calibrated", "other"):
            if only in (None, name):
                self.calibration(name, people, seed, targets)
        if only in (None, "careless"):
            self.careless(people, seed)

    def persona(self, people, seed, targets, cats):
        rnd = random.Random(seed)
        names = ["old formula, abilities", "new, abilities only", "new, interests only", "new, interests + abilities",
                 "  same, very poor ability data", "  plus CV of a career changer", "  plus CV from the same field"]
        hit1, hit5, field3 = ([0] * len(names) for _ in range(3))
        asked = 0
        all_skills = [s for s in S.K.NAMES]
        for _ in range(people):
            k = rnd.randrange(len(targets))
            t = targets[k]
            theta = [2.2 * x + rnd.gauss(0, .7) for x in t.interest]
            truth = [max(0, min(10, a + rnd.gauss(0, 1.5))) for a in t.ideal]
            ans = take_test(rnd, theta, targets, rnd.gauss(.3, .5), rnd.choice([.6, .9, 1.4]), .1)
            asked += len(ans)
            mean, cov, _ = R.posterior(ans)
            ab, var = observe_abilities(rnd, truth)
            bad, badvar = observe_abilities(rnd, truth, noise=4.0)  # twice as noisy as the engine assumes
            # career changer: skills of an unrelated job, few of the target's, some irrelevant ones
            past = targets[rnd.randrange(len(targets))].skills
            changer = [s for s in past if rnd.random() < .6] + [s for s in t.skills if rnd.random() < .25] + rnd.sample(all_skills, 2)
            near = targets[rnd.choice([i for i, c in enumerate(cats) if c == cats[k]])].skills
            same = [s for s in near if rnd.random() < .5] + [s for s in t.skills if rnd.random() < .25] + rnd.sample(all_skills, 2)
            people_ = [E.Profile(abilities=ab, avar=var), E.Profile(interests=mean, icov=cov),
                       E.Profile(mean, cov, ab, var),
                       E.Profile(mean, cov, bad, badvar), E.Profile(mean, cov, ab, var, changer), E.Profile(mean, cov, ab, var, same)]
            scores = [[old_score(ab, x.ideal) for x in targets]] + [[E.fit(p, x) for x in targets] for p in people_]
            for i, sc in enumerate(scores):
                order = ranks(sc)
                hit1[i] += order[0] == k
                hit5[i] += k in order[:5]
                field3[i] += cats[k] in {cats[j] for j in order[:3]}
        self.stdout.write(f"\npersona: finds the profession the person was generated from "
                          f"(average {asked / people:.1f} questions; chance: top-5 {500 / len(targets):.0f}%)")
        for i, n in enumerate(names):
            self.stdout.write(f"  {n:31s} first {100 * hit1[i] / people:5.1f}%   top-5 {100 * hit5[i] / people:5.1f}%   "
                              f"field in top-3 {100 * field3[i] / people:5.1f}%")

    def calibration(self, name, people, seed, targets):
        rnd = random.Random(seed + 1)
        low = E._cholesky(E.Profile().icov)
        bins = [[0, 0.0, 0] for _ in range(5)]
        for _ in range(people):
            z = [rnd.gauss(0, 1) for _ in range(6)]
            theta = [sum(low[i][j] * z[j] for j in range(i + 1)) for i in range(6)]
            truth = [max(0, min(10, rnd.gauss(5, 2.5))) for _ in range(E.DIM)]
            ans = take_test(rnd, theta, targets, rnd.gauss(0, .5), .9, 0)
            mean, cov, _ = R.posterior(ans)
            ab, var = observe_abilities(rnd, truth)
            p = E.Profile(mean, cov, ab, var)
            if name == "calibrated":
                known = E.Profile(theta, p.icov, truth, p.avar)  # same source weights, no measurement error
                sc = [E.fit(known, t) + rnd.gauss(0, E.OCC_NOISE) for t in targets]
            else:
                c = E.centred(theta)
                sc = [-math.dist(c, [1.5 * x for x in t.interest]) - math.dist(truth, t.ideal) / 5 for t in targets]
            best = set(ranks(sc)[:5])
            for i, s in enumerate(E.simulate(p, targets, draws=150)):
                b = bins[min(4, int(s["top5"] * 5))]
                b[0] += 1
                b[1] += s["top5"]
                b[2] += i in best
        self.stdout.write(f"\n{name}: stated top-5 confidence against the share that really was in the top 5")
        for i, b in enumerate(bins):
            if b[0]:
                self.stdout.write(f"  {i * 20:3d}-{i * 20 + 20}%  stated {100 * b[1] / b[0]:5.1f}%   actual {100 * b[2] / b[0]:5.1f}%   n={b[0]}")

    def careless(self, people, seed):
        rnd = random.Random(seed + 2)
        low = E._cholesky(E.Profile().icov)
        n = 18
        same = sum(R.posterior({i["id"]: v for i in R.ITEMS[:n]})[2] != "ok" for v in range(1, 6))
        rand = honest = extreme = 0
        for _ in range(people):
            z = [rnd.gauss(0, 1) for _ in range(6)]
            theta = [sum(low[i][j] * z[j] for j in range(i + 1)) for i in range(6)]
            bias, items = rnd.gauss(0, .5), rnd.sample(R.ITEMS, n)
            honest += R.posterior({i["id"]: answer(rnd, theta, i, bias, 1.0, .05) for i in items})[2] != "ok"
            extreme += R.posterior({i["id"]: 5 if answer(rnd, theta, i, bias, 1.0, .05) > 3 else 1 for i in items})[2] != "ok"
            rand += R.posterior({i["id"]: rnd.randint(1, 5) for i in items})[2] != "ok"
        self.stdout.write(f"\ncareless answers ({n} questions): same button caught {same}/5, random clicking caught "
                          f"{100 * rand / people:.0f}%, honest people wrongly flagged {100 * honest / people:.0f}%, honest people who only use 1 and 5 "
                          f"flagged {100 * extreme / people:.0f}%")
