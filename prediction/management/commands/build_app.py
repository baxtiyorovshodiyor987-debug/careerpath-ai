"""Builds the app as one HTML file that works without a server: page + engine.js + data."""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from prediction import ai_engine as E
from prediction import interests as R
from prediction import skills as K
from prediction import sources as S
from prediction.serializers import ProfessionSerializer
from prediction.services import professions

WEBAPP = settings.BASE_DIR / "webapp"
LIVE = '<script src="https://telegram.org/js/telegram-web-app.js"></script>'  # replaced by the built-in engine


def engine_data():
    names = ("DIM", "DIMENSIONS", "ABILITY_MEAN", "ABILITY_VAR", "W_INTEREST", "W_ABILITY", "W_SKILL", "W_PRIOR",
             "OCC_NOISE", "DRAWS", "TOP_K")
    const = {n: getattr(E, n) for n in names}
    const |= {n: getattr(R, n) for n in ("HEX", "NOISE", "BIAS_VAR", "MIN_ITEMS", "MAX_ITEMS")}
    const |= {"MAX_CHARS": K.MAX_CHARS, "NEGATED": K.NEGATED.pattern}
    return {"const": const, "items": R.ITEMS, "skills": K.SKILLS, "iq": S.IQ, "apps": S.APPS, "grades": S.GRADES,
            "noise": {k: v[2] for k, v in S.SOURCES.items()}, "gain": S.GAIN,
            "config": {"dimensions": E.DIMENSIONS, **S.public_config()},
            "professions": ProfessionSerializer(professions(), many=True).data}


def build():
    page = (WEBAPP / "index.html").read_text(encoding="utf-8")
    if page.count(LIVE) != 1:
        raise ValueError("webapp/index.html: Telegram skripti qatori topilmadi.")
    data = json.dumps(engine_data(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    engine = (WEBAPP / "engine.js").read_text(encoding="utf-8")
    store = ('{get(){try{return JSON.parse(localStorage.cpsrc||"{}")}catch(e){return this.m||{}}},'
             'set(v){this.m=v;try{localStorage.cpsrc=JSON.stringify(v)}catch(e){}}}')
    return page.replace(LIVE, f"<script>\n{engine}window.CPLocal=CPEngine({data},{store});\n</script>")


class Command(BaseCommand):
    help = "Serversiz ishlaydigan bitta HTML fayl yaratadi."

    def add_arguments(self, parser):
        parser.add_argument("output", type=Path)

    def handle(self, output, **kw):
        output.write_text(build(), encoding="utf-8")
        self.stdout.write(f"{output}: {output.stat().st_size // 1024} KB")
