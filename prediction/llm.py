"""Roadmap generation: cached, LLM only on cache miss, template fallback when no key / LLM fails."""
import hashlib
import json
import logging
import urllib.request

from django.conf import settings

from .ai_engine import DIMENSIONS, checksum
from .models import RoadmapCache

log = logging.getLogger(__name__)


def template_roadmap(profession, vector, gap, missing=()):
    weak = sorted(((g, d) for g, d in zip(gap, DIMENSIONS) if g > 0), reverse=True)
    lines = [f"🎯 Maqsad: {profession.title}", ""]
    if weak and missing:
        lines.append(f"1-3 oy: {missing[0]} asoslari, yonma-yon " + ", ".join(d for _, d in weak[:2]) + " bo'yicha mashq.")
    elif weak:
        lines.append("1-3 oy: " + ", ".join(f"{d} (+{g:g} ball)" for g, d in weak[:2]) + " bo'yicha asoslarni mustahkamlang.")
    elif missing:
        lines.append(f"1-3 oy: {missing[0]} bo'yicha boshlang'ich kursni tugating.")
    else:
        lines.append("1-3 oy: Ko'nikmalaringiz mos. Chuqurlashtiring va portfolio boshlang.")
    lines += [
        f"O'rganing: {', '.join(missing)}." if missing else "Asosiy ko'nikmalar sizda bor.",
        "4-6 oy: 2-3 ta amaliy ish qiling va natijasini portfolioga yig'ing.",
        "7-12 oy: Stajirovka yoki birinchi buyurtma toping, rezyume tayyorlang.",
    ]
    if profession.course_url:
        lines.append(f"📚 Tavsiya etilgan kurs: {profession.course_url}")
    return "\n".join(x for x in lines if x is not None)


def _call_llm(profession, vector, gap, missing=()):
    prompt = (
        f"Talaba ko'nikmalari (0-10): {dict(zip(DIMENSIONS, vector))}. Mos kasb: {profession.title}. "
        f"Yetishmayotgan ballar: {dict(zip(DIMENSIONS, gap))}. "
        f"O'rganishi kerak bo'lgan ko'nikmalar: {', '.join(missing) or 'yo\'q'}. O'zbekiston mehnat bozorini hisobga olib, "
        "o'zbek tilida 12 oylik qisqa yo'l xaritasi yozing: 3 bosqich, har birida 2-3 aniq qadam, "
        "bepul resurslar. 150 so'zdan oshmasin."
    )
    body = json.dumps({"model": settings.LLM_MODEL, "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": 400, "temperature": 0.5}).encode()
    req = urllib.request.Request(f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions", data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {settings.LLM_API_KEY}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["choices"][0]["message"]["content"].strip()


def get_roadmap(profession, vector, gap, student=None, missing=()):
    key = hashlib.sha256(f"{checksum(vector)}|{','.join(missing)}".encode()).hexdigest()
    hit = RoadmapCache.objects.filter(profession=profession, checksum=key).first()
    if hit and (hit.source == "llm" or not settings.LLM_API_KEY):
        return hit.roadmap_text, True
    text, source = None, "template"
    if settings.LLM_API_KEY:
        try:
            text, source = _call_llm(profession, vector, gap, missing), "llm"
        except Exception as e:  # network/quota errors must not break predictions
            log.warning("LLM failed: %s", e)
    text = text or template_roadmap(profession, vector, gap, missing)
    RoadmapCache.objects.update_or_create(profession=profession, checksum=key,
                                          defaults={"roadmap_text": text, "source": source, "student": student})
    return text, False
