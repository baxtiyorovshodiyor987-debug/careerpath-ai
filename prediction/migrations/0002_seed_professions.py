import json
from pathlib import Path

from django.db import migrations


def seed(apps, schema_editor):
    Profession = apps.get_model("prediction", "Profession")
    data = json.loads((Path(__file__).resolve().parent.parent / "professions.json").read_text())
    for title, cat, vec, desc, salary in data:
        Profession.objects.update_or_create(title=title, defaults={
            "category": cat, "ideal_vector": vec, "description": desc, "salary_range": f"{salary} so'm/oy"})


class Migration(migrations.Migration):
    dependencies = [("prediction", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
