"""The stand-alone app's JavaScript engine must give the same answers as the server."""
import json
import random
import shutil
import subprocess
import unittest

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from . import interests as R
from .management.commands.build_app import build, engine_data

RUN = """
const make=require(process.argv[1]),{data,cases}=JSON.parse(require("fs").readFileSync(0,"utf8"));
(async()=>{const out=[];for(const c of cases){let m={};const {api}=make(data,{get:()=>({...m}),set:v=>m=v}),r=[];
for(const [u,k,b] of c)r.push(await api(u,k,b));out.push(r)}console.log(JSON.stringify(out))})()
"""
CV = ["5 yil bankda ishladim: Excel, 1C, SQL. Python bilmayman", "Опыт: Django, вёрстка сайтов, Figma; английский язык",
      "Nurse, first aid, patient care", "O‘qituvchi, dars rejalash, matematika"]


@unittest.skipUnless(shutil.which("node"), "node kerak")
class ParityTests(TestCase):
    def test_same_answers_as_the_server(self):
        rnd, cases = random.Random(4), []
        for i in range(8):
            ans = {x["id"]: rnd.randint(1, 5) for x in rnd.sample(R.ITEMS, rnd.randint(12, 20))}
            full = {"riasec": ans, "cv": {"text": CV[i % 4]}, "iq": [rnd.choice([0, 1, 2, None]) for _ in range(6)],
                    "grades": [rnd.randint(2, 5) for _ in range(5)], "fitness": [rnd.randint(0, 20), rnd.randint(0, 7), 6],
                    "apps": [rnd.randint(0, 5) for _ in range(6)]}
            keys = list(full)[:1 + i] if i < 6 else list(full)[i - 5:]
            case = [[f"sources/{k}/", "POST", {"consent": True, "data": full[k]}] for k in keys]
            few = dict(list(ans.items())[:rnd.choice([0, 3, 11])])
            cases.append(case + [["profile/", "GET", None], [f"professions/{rnd.randint(1, 73)}/card/", "GET", None],
                                 ["interest-test/", "POST", {"answers": few}], ["interest-test/", "POST", {"answers": ans}]])
        run = subprocess.run(["node", "-e", RUN, str(settings.BASE_DIR / "webapp" / "engine.js")], capture_output=True, text=True,
                             input=json.dumps({"data": engine_data(), "cases": cases}, ensure_ascii=False), check=True)
        for n, (case, got) in enumerate(zip(cases, json.loads(run.stdout))):
            client = APIClient()
            client.force_authenticate(User.objects.create_user(f"u{n}"))
            for (url, method, body), js in zip(case, got):
                py = getattr(client, method.lower())(f"/api/{url}", body, format="json").json()
                with self.subTest(case=n, url=url):
                    self.compare(url, py, js)

    def compare(self, url, py, js):
        if url.startswith("interest-test"):
            # after 12 answers the stop rule uses random draws, which differ between the two languages
            if py["answered"] < R.MIN_ITEMS:
                self.assertEqual(py["item"], js["item"])
            self.assertEqual(py["quality"], js["quality"])
        elif "card" in url:
            self.assertEqual(py["reasons"], js["reasons"])
            # gains close to the 0.1 cut-off may be rounded to either side
            big = [{u["dimension"] for u in x["upgrades"] if u["match_gain"] > .25} for x in (py, js)]
            self.assertLessEqual(big[0], {u["dimension"] for u in js["upgrades"]})
            self.assertLessEqual(big[1], {u["dimension"] for u in py["upgrades"]})
            self.assertAlmostEqual(py["match"], js["match"], delta=0.11)
        else:
            for k in ("accuracy", "known", "connected", "next_source", "iq_estimate", "answer_quality", "skill_ids"):
                self.assertEqual(sorted(py[k]) if k == "connected" else py[k], sorted(js[k]) if k == "connected" else js[k], k)
            self.assertEqual(py["interests"] and py["interests"]["code"], js["interests"] and js["interests"]["code"])
            other = {x["id"]: x for x in js["map"]}
            for x in py["map"]:
                y = other[x["id"]]
                self.assertAlmostEqual(x["match"], y["match"], delta=0.11)
                self.assertAlmostEqual(x["months"], y["months"], delta=1)
                self.assertEqual((x["coverage"], x["missing"]), (y["coverage"], y["missing"]))
                self.assertAlmostEqual(x["low"], y["low"], delta=4)
                self.assertAlmostEqual(x["high"], y["high"], delta=4)
                self.assertAlmostEqual(x["top5"], y["top5"], delta=16)


class PageTests(TestCase):
    def test_server_page_and_standalone_page(self):
        page = b"".join(self.client.get("/").streaming_content).decode()
        self.assertNotIn("CPEngine(", page)
        self.assertIn("window.CPLocal=CPEngine({", build())
        self.assertEqual(self.client.get("/panel/").status_code, 200)
