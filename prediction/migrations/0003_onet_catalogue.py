import json
from pathlib import Path

from django.db import migrations, models

DATA = Path(__file__).resolve().parent.parent / "data" / "professions_v2.json"


def load(apps, schema_editor):
    """Adds the O*NET fields and new professions. Salary, texts and links edited in the admin are kept."""
    Profession = apps.get_model("prediction", "Profession")
    for row in json.loads(DATA.read_text(encoding="utf-8")):
        title = row.pop("title")
        old = Profession.objects.filter(title=title).first()
        if old:
            for k in ("title_ru", "title_en", "onet_code", "holland", "job_zone", "required_skills"):
                setattr(old, k, row[k])
            old.save()
        else:
            Profession.objects.create(title=title, **row)


class Migration(migrations.Migration):
    dependencies = [("prediction", "0002_seed_professions")]
    operations = [
        migrations.AddField("profession", "title_ru", models.CharField(blank=True, max_length=120, default=""), preserve_default=False),
        migrations.AddField("profession", "title_en", models.CharField(blank=True, max_length=120, default=""), preserve_default=False),
        migrations.AddField("profession", "onet_code", models.CharField(blank=True, max_length=10, default="", help_text="Eng yaqin O*NET-SOC kasb kodi"), preserve_default=False),
        migrations.AddField("profession", "holland", models.CharField(blank=True, max_length=3, default="", help_text="O*NET qiziqish kodi, masalan ICR"), preserve_default=False),
        migrations.AddField("profession", "job_zone", models.PositiveSmallIntegerField(blank=True, null=True, help_text="O*NET tayyorgarlik darajasi, 1..5")),
        migrations.AddField("profession", "required_skills", models.JSONField(blank=True, default=list, help_text="skills.json dagi id lar, muhimi oldinda")),
        migrations.AlterField("profession", "salary_min", models.PositiveIntegerField(blank=True, null=True, help_text="mln so'm/oy, bo'sh = ma'lumot yo'q")),
        migrations.AlterField("profession", "salary_max", models.PositiveIntegerField(blank=True, null=True, help_text="mln so'm/oy, 0 = cheklanmagan, bo'sh = ma'lumot yo'q")),
        migrations.AddField("skillrecord", "profile", models.JSONField(blank=True, default=dict, help_text="ai_engine.Profile")),
        migrations.RunPython(load, migrations.RunPython.noop),
    ]
