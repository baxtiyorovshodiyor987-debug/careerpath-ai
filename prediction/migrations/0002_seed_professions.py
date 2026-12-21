import json
from pathlib import Path

from django.db import migrations


def seed(apps, schema_editor):
    Profession = apps.get_model("prediction", "Profession")
    for row in json.loads((Path(__file__).resolve().parent.parent / "professions.json").read_text()):
        Profession.objects.update_or_create(title=row.pop("title"), defaults=row)


class Migration(migrations.Migration):
    dependencies = [("prediction", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
