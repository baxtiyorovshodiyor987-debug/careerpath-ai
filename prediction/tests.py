import json
from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from . import ai_engine as E
from . import interests as R
from . import skills as K
from . import sources as S
from .models import Profession, RoadmapCache, SkillRecord, SourceResult

DEV = [8, 7, 10, 2, 3, 3, 3, 8]


def answers(code, n=30):
    """Answers of a person with the given Holland code."""
    level = {c: 1 if i else 2 for i, c in enumerate(code)}
    return {i["id"]: 3 + i["key"] * level.get(i["dim"], -1) for i in R.ITEMS[:n]}


def sure(**kw):
    """A profile with every source known well."""
    return E.Profile(icov=[[x * .1 for x in r] for r in E.Profile().icov], avar=[.5] * 8, **kw)


class EngineTests(SimpleTestCase):
    dev = E.Target(DEV, "ICR", ["python", "sql", "git"])
    nurse = E.Target([6, 4, 4, 2, 9, 2, 8, 9], "SCI", ["nursing", "first_aid"])

    def test_empty_profile_has_no_favourite(self):
        p = E.Profile()
        self.assertEqual({E.match_percentage(p, t) for t in (self.dev, self.nurse)}, {50.0})
        self.assertEqual(p.accuracy, 10)

    def test_level_counts_not_only_shape(self):
        # the old cosine gave a uniformly weak person the same score as a strong one
        weak = sure(abilities=[x * .3 for x in DEV])
        strong = sure(abilities=[float(x) for x in DEV])
        self.assertGreater(E.match_percentage(strong, self.dev), E.match_percentage(weak, self.dev) + 5)

    def test_each_source_moves_match_the_right_way(self):
        base = E.match_percentage(E.Profile(), self.dev)
        for p in (sure(interests=[.5, 2, -1, -1, -1, 1]), E.Profile(skills=["python", "sql", "git"]),
                  E.Profile(abilities=[float(x) for x in DEV], avar=[1.0] * 8)):
            self.assertGreater(E.match_percentage(p, self.dev), base)
            self.assertGreater(E.match_percentage(p, self.dev), E.match_percentage(p, self.nurse))

    def test_simulation(self):
        p = sure(interests=[.5, 2, -1, -1, -1, 1], skills=["python", "sql", "git"])
        others = [E.Target([5] * 8, c, ["law"]) for c in ("S", "SA", "ES", "AE", "SE", "A")]
        sim = E.simulate(p, [self.dev, *others])
        self.assertEqual(sim, E.simulate(p, [self.dev, *others]))  # same profile, same answer
        self.assertAlmostEqual(sum(s["first"] for s in sim), 1)
        self.assertAlmostEqual(sum(s["top5"] for s in sim), 5)
        self.assertGreater(sim[0]["first"], .9)
        self.assertTrue(all(0 <= s["low"] <= s["high"] <= 100 for s in sim))

    def test_more_data_narrows_the_range(self):
        vague = E.Profile(interests=[.5, 2, -1, -1, -1, 1], icov=[[x * .8 for x in r] for r in E.Profile().icov])
        clear = E.Profile(interests=[.5, 2, -1, -1, -1, 1], icov=[[x * .1 for x in r] for r in E.Profile().icov])
        self.assertLess(vague.accuracy, clear.accuracy)
        self.assertLess(E.match_percentage(vague, self.dev), E.match_percentage(clear, self.dev))

    def test_upgrades_and_months(self):
        ups = E.upgrades(sure(abilities=[3.0] * 8), self.dev)
        self.assertTrue(ups and all(u["match_gain"] > 0 for u in ups))
        novice, skilled = E.Profile(), E.Profile(skills=["python", "sql", "git"])
        self.assertLess(E.months_to_learn(skilled, self.dev, 12), E.months_to_learn(novice, self.dev, 12))
        self.assertGreaterEqual(E.months_to_learn(novice, self.nurse, 72), 36)  # licensed study stays long

    def test_validation_and_leagues(self):
        for bad in ([1, 2], [1] * 7 + [11], [1] * 7 + [float("nan")], "abc"):
            with self.assertRaises(ValueError):
                E.validate_vector(bad)
        self.assertEqual(E.league(E.points(91.2)), "Olmos")
        self.assertEqual(E.league(550), "Bronza")


class InterestTests(SimpleTestCase):
    def test_recovers_code_and_ignores_agreement_bias(self):
        mean, cov, q = R.posterior(answers("ICR"))
        self.assertEqual(q, "ok")
        self.assertEqual(R.RIASEC[max(range(6), key=mean.__getitem__)], "I")
        self.assertLess(cov[0][0], .3)
        shifted = {k: min(5, v + 1) for k, v in answers("ICR").items()}  # agrees with everything a bit more
        self.assertEqual(R.RIASEC[max(range(6), key=R.posterior(shifted)[0].__getitem__)], "I")

    def test_careless(self):
        for v in (1, 3, 5):
            mean, cov, q = R.posterior({i["id"]: v for i in R.ITEMS[:20]})
            self.assertEqual(q, "same")
            self.assertEqual(max(map(abs, mean)), 0)
        clash = {i["id"]: 5 if int(i["id"][1]) % 2 else 1 for i in R.ITEMS}
        self.assertEqual(R.posterior(clash)[2], "noisy")
        extreme = {k: 5 if v > 3 else 1 for k, v in answers("ICR").items()}  # a style, not carelessness
        self.assertEqual(R.posterior(extreme)[2], "ok")

    def test_adaptive_order_is_balanced_first(self):
        ans = {}
        for _ in range(R.MIN_ITEMS):
            it = R.next_item(ans)
            ans[it["id"]] = 4
        self.assertEqual(len({(R.BY_ID[k]["dim"], R.BY_ID[k]["key"]) for k in ans}), 12)
        while (it := R.next_item(ans, [[1, -1, 0, 0, 0, 0]])):
            self.assertNotIn(it["id"], ans)
            ans[it["id"]] = 2
        self.assertEqual(len(ans), 30)

    def test_validation(self):
        for bad in ({"X1": 3}, {"R1": 6}, {"R1": True}, {"R1": "3"}, [1]):
            with self.assertRaises(ValueError):
                R.validate(bad)


class SkillTests(SimpleTestCase):
    def test_three_languages(self):
        self.assertEqual(K.extract("Python va Django bilan 3 yil, PostgreSQL"), ["python", "sql"])
        self.assertEqual(set(K.extract("Главный бухгалтер: 1С, налоги, Excel")), {"accounting", "onec", "tax", "excel"})
        self.assertIn("nursing", K.extract("Worked as a nurse in a city hospital"))
        self.assertIn("pedagogy", K.extract("Maktabda o‘qituvchi"))  # typographic apostrophe

    def test_no_false_matches(self):
        self.assertEqual(K.extract("Taxminan auditoriya, nursery, cookies, reaction"), [])
        self.assertEqual(K.extract("SQL bilaman, Python bilmayman. No experience in Excel"), ["sql"])

    def test_limits(self):
        for bad in ("", None, 5, "a" * (K.MAX_CHARS + 1)):
            with self.assertRaises(ValueError):
                K.extract(bad)


class DataTests(TestCase):
    """The catalogue is loaded by migrations 0002 and 0003."""

    def test_catalogue(self):
        rows = list(Profession.objects.all())
        self.assertEqual(len(rows), 73)
        for p in rows:
            E.validate_vector(p.ideal_vector)
            self.assertRegex(p.onet_code, r"^\d\d-\d{4}\.\d\d$")
            self.assertTrue(1 <= len(p.holland) <= 3 and set(p.holland) <= set(R.RIASEC), p.title)
            self.assertTrue(p.title_ru and p.title_en and p.required_skills)
            self.assertLessEqual(set(p.required_skills), K.IDS)
        old = Profession.objects.get(title="Backend dasturchi")
        self.assertEqual((old.salary_min, old.salary_max), (8, 30))

    def test_every_profession_is_reachable(self):
        """Someone who has the profession's own profile must see it in the top five."""
        rows = list(Profession.objects.all())
        targets = [E.Target.of(p) for p in rows]
        for i, (p, t) in enumerate(zip(rows, targets)):
            me = sure(interests=[1.5 * x for x in t.interest], abilities=t.ideal, skills=t.skills)
            order = sorted(range(len(rows)), key=lambda j: -E.fit(me, targets[j]))
            self.assertIn(i, order[:5], p.title)


def client_with_guest():
    c = APIClient()
    token = c.post("/api/auth/guest/", {"full_name": "Ali Valiyev"}, format="json").data["token"]
    c.credentials(HTTP_AUTHORIZATION="Token " + token)
    return c


@override_settings(LLM_API_KEY="")
class ApiTests(TestCase):
    def post(self, c, key, data, consent=True):
        return c.post(f"/api/sources/{key}/", {"consent": consent, "data": data}, format="json")

    def test_config(self):
        r = APIClient().get("/api/sources/")
        self.assertEqual(len(r.data["dimensions"]), 8)
        self.assertNotIn("answer", str(r.data["iq"]))
        self.assertEqual(r.data["sources"][0]["key"], "riasec")

    def test_interest_test_flow(self):
        c, ans, person = APIClient(), {}, answers("ICR")
        for _ in range(R.MAX_ITEMS + 1):
            r = c.post("/api/interest-test/", {"answers": ans, "lang": "ru"}, format="json")
            if r.data["done"]:
                break
            ans[r.data["item"]["id"]] = person[r.data["item"]["id"]]
        self.assertTrue(r.data["done"])
        self.assertTrue(R.MIN_ITEMS <= len(ans) <= R.MAX_ITEMS)
        self.assertEqual(r.data["interests"]["code"][0], "I")
        self.assertEqual(c.post("/api/interest-test/", {"answers": {"R1": 9}}, format="json").status_code, 400)
        self.assertEqual(c.post("/api/interest-test/", {"answers": [1]}, format="json").status_code, 400)

    def test_source_flow_map_and_card(self):
        c = client_with_guest()
        r = c.get("/api/profile/")
        self.assertEqual(r.data["accuracy"], 10)
        self.assertEqual(r.data["next_source"], "riasec")
        self.assertIsNone(r.data["interests"])
        good_iq = [q[2] for q in S.IQ]
        self.assertEqual(self.post(c, "iq", good_iq, consent=False).status_code, 400)
        self.assertEqual(self.post(c, "iq", [1, 2]).status_code, 400)
        self.assertEqual(self.post(c, "nope", []).status_code, 404)
        self.assertEqual(self.post(c, "riasec", answers("ICR", 5)).status_code, 400)
        self.assertEqual(self.post(c, "cv", {"skills": ["nope"]}).status_code, 400)
        self.assertEqual(self.post(c, "cv", {"skills": [["x"]]}).status_code, 400)
        self.assertEqual(self.post(c, "iq", good_iq).status_code, 201)
        self.post(c, "riasec", answers("ICR"))
        r = self.post(c, "cv", {"text": "Python, Django, SQL, Git, Linux. Maxfiy-matn-123"})
        self.assertGreater(r.data["accuracy"], 50)
        self.assertEqual(r.data["map"][0]["category"], "IT")
        self.assertEqual(len(r.data["map"]), Profession.objects.count())
        self.assertAlmostEqual(sum(x["probability"] for x in r.data["map"]), 100, delta=0.5)
        self.assertTrue(all(x["low"] <= x["match"] + .5 and x["match"] - .5 <= x["high"] for x in r.data["map"]))
        self.assertNotIn(r.data["explore"][0]["category"], {x["category"] for x in r.data["map"][:5]})
        stored = json.dumps(list(SourceResult.objects.values_list("scores", "extra")))
        self.assertNotIn("Maxfiy", stored)  # raw CV text and answers are not kept
        self.assertNotIn("R1", stored)
        card = c.get(f"/api/professions/{r.data['map'][0]['id']}/card/").data
        for key in ("salary", "months_to_learn", "upgrades", "points", "league", "leaderboard", "roadmap", "why", "parts"):
            self.assertIn(key, card)
        self.assertEqual(card["match"], r.data["map"][0]["match"])
        self.assertTrue(card["why"] and card["leaderboard"][0]["me"])
        self.assertEqual(SkillRecord.objects.count(), 3)
        self.assertEqual(c.delete("/api/sources/riasec/").status_code, 204)
        self.assertFalse(SourceResult.objects.filter(source="riasec").exists())

    def test_auth_required_and_isolation(self):
        self.assertEqual(APIClient().get("/api/profile/").status_code, 401)
        a, b = client_with_guest(), client_with_guest()
        self.post(a, "grades", [5, 5, 3, 4, 3])
        self.assertEqual(len(a.get("/api/records/").data), 1)
        self.assertEqual(b.get("/api/records/").data, [])

    def test_predict_anonymous(self):
        r = APIClient().post("/api/predict/", {"vector": DEV, "interests": [.5, 2, -1, -1, -1, 1],
                                               "skills": ["backend", "python", "sql"]}, format="json")
        self.assertEqual(r.data["map"][0]["title"], "Backend dasturchi")
        self.assertEqual(APIClient().post("/api/predict/", {"vector": DEV}, format="json").status_code, 200)
        for bad in ({"vector": [0] * 8}, {"vector": DEV, "interests": [1]}, {"vector": DEV, "skills": ["x"]}):
            self.assertEqual(APIClient().post("/api/predict/", bad, format="json").status_code, 400)

    @override_settings(LLM_API_KEY="k")
    def test_llm_cached_and_fallback(self):
        with mock.patch("prediction.llm._call_llm", return_value="AI reja") as m:
            for _ in range(2):
                r = APIClient().post("/api/predict/", {"vector": DEV}, format="json")
            self.assertEqual(m.call_count, 1)
            self.assertTrue(r.data["roadmap_cached"])
        RoadmapCache.objects.all().delete()
        with mock.patch("prediction.llm._call_llm", side_effect=OSError):
            r = APIClient().post("/api/predict/", {"vector": DEV}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(RoadmapCache.objects.get().source, "template")
