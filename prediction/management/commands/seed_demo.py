import random

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from accounts.models import StudentProfile
from companies.models import Company, JobOffer
from prediction import interests as R
from prediction import services
from prediction import sources as S
from prediction.models import SourceResult

PERSONAS = {
    "demo_it": ("Aziz Karimov", {"iq": [1] * 6, "riasec": "ICR", "cv": "Python, SQL va Git bilan ishlayman, algoritmlar, ingliz tili", "apps": [3, 0, 1, 1, 2, 0], "fitness": [5, 1, 6], "grades": [5, 5, 3, 4, 3]}),
    "demo_med": ("Madina Yusupova", {"iq": [1, 1, 0, 1, 1, 1], "riasec": "ISR", "cv": "Biologiya, kimyo, birinchi yordam kursi, ingliz tili", "apps": [0, 0, 1, 0, 3, 0], "fitness": [7, 2, 8], "grades": [4, 3, 5, 5, 4]}),
    "demo_biz": ("Jasur Toshmatov", {"iq": [1, 1, 0, 1, 0, 1], "riasec": "SER", "cv": "Fitnes murabbiy yordamchisi, tadbir tashkil qilganman", "apps": [0, 0, 4, 1, 0, 1], "fitness": [12, 5, 6], "grades": [3, 2, 4, 3, 5]}),
}
NAMES = ["Dilnoza", "Sardor", "Malika", "Bekzod", "Nilufar", "Otabek", "Sevara", "Jahongir", "Kamola", "Rustam", "Zarina", "Ulug'bek"]
OFFERS = [("Navo Soft (demo)", "IT", "Backend va frontend stajyorlari", 6), ("Shifo Klinika (demo)", "Tibbiyot", "Hamshira va reabilitatsiya stajyori", 4),
          ("Olimp Fit (demo)", "Sport", "Fitnes murabbiy yordamchisi", 5), ("Bozor Group (demo)", "Biznes", "Savdo va marketing stajyori", 8)]


def fill(username, name, data, visible=False):
    user, _ = User.objects.get_or_create(username=username)
    user.set_password("demo12345")
    user.save()
    st, _ = StudentProfile.objects.update_or_create(user=user, defaults={"full_name": name, "university": "TATU", "visible_to_companies": visible})
    st.records.all().delete()
    st.sources.all().delete()
    for key, raw in data.items():
        if key == "iq":
            raw = [S.IQ[i][2] if ok else (S.IQ[i][2] + 1) % 3 for i, ok in enumerate(raw)]
        if key == "riasec":  # answers of someone with this Holland code
            raw = {i["id"]: 3 + i["key"] * {0: 2, 1: 1, 2: 1}.get(raw.find(i["dim"]), -1) for i in R.ITEMS}
        if key == "cv":
            raw = {"text": raw}
        scores, extra = S.SOURCES[key][4](raw)
        SourceResult.objects.create(student=st, source=key, scores=scores, extra=extra)
        services.snapshot(st, semester=1)
    return st


class Command(BaseCommand):
    help = "Demo: 3 talaba (parol demo12345), 12 ta reyting ishtirokchisi, 4 ta kompaniya e'loni"

    def handle(self, *args, **opts):
        rnd = random.Random(7)
        for username, (name, data) in PERSONAS.items():
            st = fill(username, name, data, visible=True)
            r = st.records.last()
            self.stdout.write(f"{name}: {r.top_profession} {r.top_match}% (ma'lumot to'liqligi {r.accuracy}%)")
        for i, n in enumerate(NAMES):
            fill(f"demo_user{i}", n, {
                "iq": [rnd.random() < .6 for _ in S.IQ], "riasec": "".join(rnd.sample(R.RIASEC, 3)),
                "apps": [rnd.choice([0, .5, 1, 2, 3]) for _ in S.APPS], "fitness": [rnd.randint(2, 14), rnd.randint(0, 6), rnd.randint(3, 9)],
                "grades": [rnd.randint(3, 5) for _ in S.GRADES]}, visible=rnd.random() < .5)
        for i, (cname, cat, title, quota) in enumerate(OFFERS):
            owner, _ = User.objects.get_or_create(username=f"demo_company{i}")
            owner.set_password("demo12345")
            owner.save()
            c, _ = Company.objects.update_or_create(owner=owner, defaults={"name": cname, "verified": True})
            JobOffer.objects.update_or_create(company=c, title=title, defaults={"category": cat, "quota": quota})
        self.stdout.write("Kompaniyalar: demo_company0..3 / demo12345")
