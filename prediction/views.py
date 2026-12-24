from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.models import StudentProfile

from . import ai_engine as E
from . import interests as R
from . import services
from . import sources as S
from .ai_engine import DIMENSIONS
from .llm import get_roadmap
from .models import Profession, RoadmapCache, SkillRecord, SourceResult
from .serializers import (ProfessionSerializer, RoadmapSerializer, SkillRecordSerializer, SourceInputSerializer,
                          VectorSerializer)

NOTE = ("Moslik model bahosi: ma'lumotlaringiz kasb talabiga qanchalik yaqin. Kasbda muvaffaqiyat yoki "
        "ishga joylashish ehtimoli emas.")


def _student(request):
    return StudentProfile.objects.get_or_create(user=request.user)[0]


class ProfessionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Profession.objects.all().order_by("category", "title")
    serializer_class = ProfessionSerializer
    permission_classes = [permissions.AllowAny]


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def source_config(request):
    return Response({"dimensions": DIMENSIONS, **S.public_config()})


@api_view(["POST", "DELETE"])
@permission_classes([permissions.IsAuthenticated])
def source(request, key):
    if key not in S.SOURCES:
        return Response({"detail": "Bunday manba yo'q."}, status=404)
    student = _student(request)
    if request.method == "DELETE":  # consent withdrawn: scores are deleted
        SourceResult.objects.filter(student=student, source=key).delete()
        services.snapshot(student)
        return Response(status=204)
    s = SourceInputSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    try:
        scores, extra = S.SOURCES[key][4](s.validated_data["data"])
    except (ValueError, TypeError) as e:
        return Response({"data": [str(e)]}, status=400)
    SourceResult.objects.update_or_create(student=student, source=key, defaults={"scores": scores, "extra": extra})
    services.snapshot(student)
    return Response(_profile_payload(student), status=201)


def _profile_payload(student):
    prof = services.student_profile(student)
    items, fields = services.career_map(services.load_profile(student)[0])
    return {"name": student.full_name, "dimensions": DIMENSIONS, **prof, "map": items, "fields": fields,
            "explore": services.explore(items), "note": NOTE}


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def my_profile(request):
    return Response(_profile_payload(_student(request)))


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def profession_card(request, pk):
    student = _student(request)
    me = services.load_profile(student)[0]
    p = get_object_or_404(Profession, pk=pk)
    card = services.profession_card(p, student, me)
    card["roadmap"], card["roadmap_cached"] = get_roadmap(p, me.abilities, list(card["gap"].values()), student,
                                                          card["missing_skills"])
    card["visible_to_companies"] = student.visible_to_companies
    return Response(card)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def interest_test(request):
    """Stateless adaptive test: send the answers so far, get the next question. Nothing is stored here."""
    answers = request.data.get("answers", {})
    lang = request.data.get("lang", "uz")
    try:
        R.validate(answers)
    except ValueError as e:
        return Response({"answers": [str(e)]}, status=400)
    n = len(answers)
    p = E.Profile()
    p.interests, p.icov, quality = R.posterior(answers)
    contrasts, done = [], n >= R.MAX_ITEMS
    if R.MIN_ITEMS <= n < R.MAX_ITEMS:
        targets = [E.Target.of(x) for x in services.professions()]
        sims = E.simulate(p, targets, draws=120)
        lead = sorted(range(len(targets)), key=lambda i: -E.fit(p, targets[i]))[:8]
        contrasts = [[a - b for a, b in zip(targets[lead[0]].interest, targets[j].interest)] for j in lead[1:]]
        done = E.settled([sims[i]["top5"] for i in lead[:E.TOP_K]])
    item = None if done else R.next_item(answers, contrasts)
    return Response({"done": item is None, "answered": n, "min": R.MIN_ITEMS, "max": R.MAX_ITEMS,
                     "item": item and R.item_text(item, lang), "quality": quality,
                     "interests": services.interest_summary(p)})


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def predict(request):
    """Stateless: map for given abilities and optional interests and skills (no account needed)."""
    s = VectorSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    if sum(d["vector"]) < 1:
        return Response({"detail": "Ma'lumot yetarli emas: ko'rsatkichlarni kiriting."}, status=400)
    p = E.Profile(abilities=d["vector"], avar=[1.0] * E.DIM, skills=d.get("skills"))
    if "interests" in d:
        p.interests = d["interests"]
        p.icov = [[x * 0.2 for x in row] for row in p.icov]
    items, fields = services.career_map(p)
    top = Profession.objects.get(pk=items[0]["id"])
    t = E.Target.of(top)
    missing = services.skill_names([x for x in t.skills if x not in (p.skills or [])])
    roadmap, cached = get_roadmap(top, p.abilities, E.skill_gap(p.abilities, t.ideal), missing=missing)
    return Response({"dimensions": DIMENSIONS, "vector": p.abilities, "map": items, "fields": fields,
                     "explore": services.explore(items), "roadmap": roadmap, "roadmap_cached": cached, "note": NOTE})


class MyRecordsView(generics.ListAPIView):
    serializer_class = SkillRecordSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SkillRecord.objects.filter(student__user=self.request.user)


class MyRoadmapsView(generics.ListAPIView):
    serializer_class = RoadmapSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return RoadmapCache.objects.filter(student__user=self.request.user).order_by("-updated_at")
