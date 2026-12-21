from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from . import ai_engine as E
from . import sources as S
from .models import Profession, RoadmapCache, SkillRecord, SourceResult

AI = [9, 9, 9, 3, 3, 4, 3, 8]


class EngineTests(SimpleTestCase):
    def test_cosine(self):
        self.assertAlmostEqual(E.calculate_cosine_similarity([1, 2, 3], [2, 4, 6]), 1.0)
        self.assertEqual(E.calculate_cosine_similarity([0, 0, 0], [1, 2, 3]), 0.0)

    def test_match_and_probabilities(self):
        self.assertEqual(E.match_percentage(AI, AI), 100.0)
        p = E.probabilities(AI, [AI, [1, 1, 1, 9, 9, 9, 9, 1]])
        self.assertAlmostEqual(sum(p), 100.0)
        self.assertGreater(p[0], 99)
        # less data -> flatter distribution
        self.assertLess(E.probabilities(AI, [AI, [5] * 8], 10)[0], E.probabilities(AI, [AI, [5] * 8], 100)[0])

    def test_upgrades_only_positive(self):
        ideals = [[9, 9, 9, 3, 3, 4, 3, 8], [3, 2, 2, 9, 9, 8, 4, 4]]
        ups = E.upgrades([5, 5, 5, 5, 5, 5, 5, 5], ideals, 0, 60)
        self.assertTrue(ups and all(u["probability_gain"] > 0 for u in ups))

    def test_points_league_months(self):
        self.assertEqual(E.league(E.points(91.2)), "Olmos")
        self.assertEqual(E.league(550), "Bronza")
        self.assertEqual(E.months_to_learn(AI, AI, 12), 2)
        self.assertGreater(E.months_to_learn([2] * 8, AI, 12), 6)

    def test_validation(self):
        for bad in ([1, 2], [1] * 7 + [11], "abc"):
            with self.assertRaises(ValueError):
                E.validate_vector(bad)

    def test_sources(self):
        e, extra = S.score_iq([q[2] for q in S.IQ])
        self.assertEqual(e[0], 10)
        self.assertEqual(extra["correct"], 6)
        self.assertEqual(S.score_fitness([16, 7, 9])[0][6], 10)
        with self.assertRaises(ValueError):
            S.score_grades([5, 5])
        self.assertEqual(S.combine([]), [5.0] * 8)
        self.assertEqual(S.accuracy(list(S.SOURCES)), 100)


def client_with_guest():
    c = APIClient()
    token = c.post("/api/auth/guest/", {"full_name": "Ali Valiyev"}, format="json").data["token"]
    c.credentials(HTTP_AUTHORIZATION="Token " + token)
    return c


@override_settings(LLM_API_KEY="")
class ApiTests(TestCase):
    """Professions are seeded by migration 0002."""

    def test_seeded_and_config(self):
        self.assertGreaterEqual(Profession.objects.count(), 20)
        r = APIClient().get("/api/sources/")
        self.assertEqual(len(r.data["dimensions"]), 8)
        self.assertNotIn("answer", str(r.data["iq"]))

    def test_source_flow_map_and_card(self):
        c = client_with_guest()
        self.assertEqual(c.get("/api/profile/").data["accuracy"], 10)
        self.assertEqual(c.post("/api/sources/iq/", {"consent": False, "data": [1] * 6}, format="json").status_code, 400)
        self.assertEqual(c.post("/api/sources/iq/", {"consent": True, "data": [1, 2]}, format="json").status_code, 400)
        self.assertEqual(c.post("/api/sources/nope/", {"consent": True, "data": []}, format="json").status_code, 404)
        r = c.post("/api/sources/iq/", {"consent": True, "data": [q[2] for q in S.IQ]}, format="json")
        self.assertEqual(r.status_code, 201)
        r = c.post("/api/sources/interests/", {"consent": True, "data": [1, 0, 0, 0, 0, 1, 0, 0, 1, 1]}, format="json")
        self.assertEqual(r.data["accuracy"], 50)
        self.assertEqual(r.data["next_source"], "apps")
        self.assertEqual(r.data["iq_estimate"], 127)
        self.assertEqual(len(r.data["map"]), Profession.objects.count())
        self.assertAlmostEqual(sum(x["probability"] for x in r.data["map"]), 100, delta=0.5)
        self.assertEqual(r.data["map"][0]["category"], "IT")
        card = c.get(f"/api/professions/{r.data['map'][0]['id']}/card/").data
        for key in ("salary", "months_to_learn", "upgrades", "points", "league", "leaderboard", "roadmap"):
            self.assertIn(key, card)
        self.assertTrue(card["leaderboard"][0]["me"])
        self.assertEqual(SkillRecord.objects.count(), 2)
        # withdrawing consent removes the scores
        self.assertEqual(c.delete("/api/sources/iq/").status_code, 204)
        self.assertFalse(SourceResult.objects.filter(source="iq").exists())

    def test_auth_required_and_isolation(self):
        self.assertEqual(APIClient().get("/api/profile/").status_code, 401)
        a, b = client_with_guest(), client_with_guest()
        a.post("/api/sources/grades/", {"consent": True, "data": [5, 5, 3, 4, 3]}, format="json")
        self.assertEqual(len(a.get("/api/records/").data), 1)
        self.assertEqual(b.get("/api/records/").data, [])

    def test_predict_anonymous(self):
        r = APIClient().post("/api/predict/", {"vector": AI}, format="json")
        self.assertEqual(r.data["map"][0]["title"], "AI/ML muhandisi")
        self.assertEqual(APIClient().post("/api/predict/", {"vector": [0] * 8}, format="json").status_code, 400)

    @override_settings(LLM_API_KEY="k")
    def test_llm_cached_and_fallback(self):
        with mock.patch("prediction.llm._call_llm", return_value="AI reja") as m:
            for _ in range(2):
                r = APIClient().post("/api/predict/", {"vector": AI}, format="json")
            self.assertEqual(m.call_count, 1)
            self.assertTrue(r.data["roadmap_cached"])
        RoadmapCache.objects.all().delete()
        with mock.patch("prediction.llm._call_llm", side_effect=OSError):
            r = APIClient().post("/api/predict/", {"vector": AI}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(RoadmapCache.objects.get().source, "template")
