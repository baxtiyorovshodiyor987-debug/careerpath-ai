from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from accounts.models import StudentProfile
from prediction.ai_engine import predict_best_professions
from prediction.models import Profession, SkillRecord

DEMO = {
    "demo_it": ("Aziz (IT)", [[8, 6, 7, 3, 5], [8, 9, 9, 2, 4]]),
    "demo_med": ("Madina (Tibbiyot)", [[7, 3, 7, 3, 4], [8, 2, 9, 2, 4]]),
    "demo_biz": ("Jasur (Biznes)", [[5, 3, 6, 5, 8], [5, 4, 7, 5, 10]]),
}


class Command(BaseCommand):
    help = "3 ta demo talaba (parol: demo12345) va ularning 2 semestrlik natijalari"

    def handle(self, *args, **opts):
        profs = list(Profession.objects.all())
        for username, (name, vectors) in DEMO.items():
            user, _ = User.objects.get_or_create(username=username)
            user.set_password("demo12345")
            user.save()
            student, _ = StudentProfile.objects.update_or_create(user=user, defaults={"full_name": name, "university": "TATU"})
            student.records.all().delete()
            for sem, vec in enumerate(vectors, 1):
                p, pct, _ = predict_best_professions(vec, profs)[0]
                SkillRecord.objects.create(student=student, semester=sem, vector=vec, top_profession=p, top_match=pct)
                self.stdout.write(f"{name} {sem}-semestr: {p.title} {pct}%")
