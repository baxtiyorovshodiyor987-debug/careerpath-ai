from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from prediction import sources as S
from prediction.tests import answers, client_with_guest

from .models import Company, JobOffer


class CompanyTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("hr")
        self.company = Company.objects.create(owner=self.owner, name="Navo Soft", verified=True)
        self.hr = APIClient()
        self.hr.force_authenticate(self.owner)

    def it_student(self):
        c = client_with_guest()
        c.post("/api/sources/iq/", {"consent": True, "data": [q[2] for q in S.IQ]}, format="json")
        c.post("/api/sources/riasec/", {"consent": True, "data": answers("ICR")}, format="json")
        c.post("/api/sources/cv/", {"consent": True, "data": {"text": "Python, Django, SQL, Git, Linux"}}, format="json")
        return c

    def test_offer_targeted_and_shown_once(self):
        it = JobOffer.objects.create(company=self.company, category="IT", title="Backend stajyor", quota=5)
        JobOffer.objects.create(company=self.company, category="Sport", title="Murabbiy", quota=2)
        s = self.it_student()
        r = s.get("/api/offers/next/")
        self.assertEqual(r.data["offer"]["id"], it.id)
        self.assertIsNone(s.get("/api/offers/next/").data["offer"])  # sport is too far, IT already shown
        self.assertEqual(s.post(f"/api/offers/{it.id}/apply/").status_code, 200)
        cands = self.hr.get("/api/company/candidates/?category=IT").data["candidates"]
        self.assertEqual(cands[0]["name"], "Ali Valiyev")
        self.assertTrue(cands[0]["applied"])

    def test_low_accuracy_gets_no_offer(self):
        JobOffer.objects.create(company=self.company, category="IT", title="x")
        self.assertIsNone(client_with_guest().get("/api/offers/next/").data["offer"])

    def test_candidates_anonymous_without_consent(self):
        self.it_student()
        self.assertIsNone(self.hr.get("/api/company/candidates/?category=IT").data["candidates"][0]["name"])

    def test_company_permissions(self):
        self.assertEqual(client_with_guest().get("/api/company/candidates/?category=IT").status_code, 403)
        self.company.verified = False
        self.company.save()
        self.assertEqual(self.hr.post("/api/company/offers/", {"category": "IT", "title": "x"}, format="json").status_code, 403)
        self.company.verified = True
        self.company.save()
        r = self.hr.post("/api/company/offers/", {"category": "IT", "title": "Data analitik", "quota": 3}, format="json")
        self.assertEqual(r.status_code, 201)
