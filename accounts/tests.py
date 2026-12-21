import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

BOT = "123:ABC"


def signed(user):
    data = {"auth_date": str(int(time.time())), "user": json.dumps(user)}
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", BOT.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


@override_settings(TELEGRAM_BOT_TOKEN=BOT)
class TelegramAuthTests(TestCase):
    def test_valid_and_tampered(self):
        c = APIClient()
        init = signed({"id": 42, "first_name": "Ali"})
        r1 = c.post("/api/auth/telegram/", {"init_data": init}, format="json")
        r2 = c.post("/api/auth/telegram/", {"init_data": init}, format="json")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.data["token"], r2.data["token"])
        bad = init.replace("42", "43")
        self.assertEqual(c.post("/api/auth/telegram/", {"init_data": bad}, format="json").status_code, 403)

    def test_login(self):
        c = APIClient()
        c.post("/api/auth/register/", {"username": "ali", "password": "parol12345"}, format="json")
        self.assertIn("token", c.post("/api/auth/login/", {"username": "ali", "password": "parol12345"}, format="json").data)
        self.assertEqual(c.post("/api/auth/login/", {"username": "ali", "password": "x"}, format="json").status_code, 400)


class GuestTests(TestCase):
    def test_guest_and_consent_toggle(self):
        c = APIClient()
        t = c.post("/api/auth/guest/", {"full_name": "Ali"}, format="json").data["token"]
        c.credentials(HTTP_AUTHORIZATION="Token " + t)
        self.assertFalse(c.get("/api/users/me/").data["visible_to_companies"])
        self.assertTrue(c.patch("/api/users/me/", {"visible_to_companies": True}, format="json").data["visible_to_companies"])
