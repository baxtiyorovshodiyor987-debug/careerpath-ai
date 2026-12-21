from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from . import ai_engine
from .models import Profession, RoadmapCache, SkillRecord


class EngineTests(SimpleTestCase):
    def test_cosine(self):
        self.assertAlmostEqual(ai_engine.calculate_cosine_similarity([1, 2, 3], [1, 2, 3]), 1.0)
        self.assertAlmostEqual(ai_engine.calculate_cosine_similarity([1, 2, 3], [2, 4, 6]), 1.0)
        self.assertEqual(ai_engine.calculate_cosine_similarity([0, 0, 0], [1, 2, 3]), 0.0)

    def test_match_range(self):
        self.assertEqual(ai_engine.match_percentage([9, 9, 10, 2, 4], [9, 9, 10, 2, 4]), 100.0)
        self.assertEqual(ai_engine.match_percentage([10, 0, 5, 5, 5], [0, 10, 5, 5, 5]), 0.0)

    def test_validation(self):
        for bad in ([1, 2], [1, 2, 3, 4, 11], "abc"):
            with self.assertRaises(ValueError):
                ai_engine.validate_vector(bad)
        with self.assertRaises(ai_engine.NotEnoughData):
            ai_engine.predict_best_professions([0, 0, 0, 0, 0], [])


class ApiTests(TestCase):
    """Professions are seeded by migration 0002."""

    def setUp(self):
        self.c = APIClient()

    def test_seeded(self):
        self.assertGreaterEqual(Profession.objects.count(), 15)
        self.assertEqual(self.c.get("/api/professions/").status_code, 200)

    @override_settings(LLM_API_KEY="")
    def test_predict_anonymous(self):
        r = self.c.post("/api/predict/", {"vector": [9, 9, 10, 2, 4]}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["results"][0]["title"], "AI/ML muhandisi")
        self.assertEqual(len(r.data["results"]), 3)
        self.assertTrue(r.data["roadmap"])
        self.assertFalse(SkillRecord.objects.exists())

    def test_archetypes(self):
        for vec, cat in (([2, 2, 5, 10, 6], "Dizayn"), ([4, 3, 6, 6, 10], "Biznes")):
            r = self.c.post("/api/predict/", {"vector": vec}, format="json")
            self.assertEqual(r.data["results"][0]["category"], cat)

    def test_predict_errors(self):
        self.assertEqual(self.c.post("/api/predict/", {"vector": [1, 2]}, format="json").status_code, 400)
        self.assertEqual(self.c.post("/api/predict/", {"vector": [0] * 5}, format="json").status_code, 400)

    @override_settings(LLM_API_KEY="k")
    def test_llm_cached(self):
        with mock.patch("prediction.llm._call_llm", return_value="AI reja") as m:
            for _ in range(2):
                r = self.c.post("/api/predict/", {"vector": [8, 9, 9, 2, 4]}, format="json")
                self.assertEqual(r.data["roadmap"], "AI reja")
            self.assertEqual(m.call_count, 1)
            self.assertTrue(r.data["roadmap_cached"])

    @override_settings(LLM_API_KEY="k")
    def test_llm_failure_falls_back(self):
        with mock.patch("prediction.llm._call_llm", side_effect=OSError):
            r = self.c.post("/api/predict/", {"vector": [8, 9, 9, 2, 4]}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(RoadmapCache.objects.get().source, "template")

    def test_auth_flow_and_history(self):
        r = self.c.post("/api/auth/register/", {"username": "ali", "password": "parol12345", "full_name": "Ali"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.c.credentials(HTTP_AUTHORIZATION="Token " + r.data["token"])
        self.assertEqual(self.c.get("/api/users/me/").data["full_name"], "Ali")
        self.c.post("/api/predict/", {"vector": [8, 6, 7, 3, 5], "semester": 1}, format="json")
        self.c.post("/api/predict/", {"vector": [8, 9, 9, 2, 4], "semester": 2}, format="json")
        self.assertEqual(len(self.c.get("/api/records/").data), 2)
        self.assertEqual(len(self.c.get("/api/roadmaps/me/").data), 2)
        other = APIClient()
        other.force_authenticate(User.objects.create_user("vali"))
        self.assertEqual(other.get("/api/records/").data, [])
        self.assertEqual(APIClient().get("/api/records/").status_code, 401)
