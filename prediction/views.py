from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.models import StudentProfile

from . import services
from . import sources as S
from .ai_engine import DIMENSIONS, NotEnoughData, predict_best_professions
from .llm import get_roadmap
from .models import Profession, RoadmapCache, SkillRecord, SourceResult
from .serializers import (ProfessionSerializer, RoadmapSerializer, SkillRecordSerializer, SourceInputSerializer,
                          VectorSerializer)

NOTE = "Ehtimol model bahosi: profilingizga eng o'xshash kasblar. Ishga joylashish kafolati emas."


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
        scores, extra = S.SOURCES[key][5](s.validated_data["data"])
    except (ValueError, TypeError) as e:
        return Response({"data": [str(e)]}, status=400)
    SourceResult.objects.update_or_create(student=student, source=key, defaults={"scores": scores, "extra": extra})
    services.snapshot(student)
    return Response(_profile_payload(student), status=201)


def _profile_payload(student):
    prof = services.student_profile(student)
    items, fields = services.career_map(prof["vector"], prof["accuracy"])
    return {"name": student.full_name, "dimensions": DIMENSIONS, **prof, "map": items, "fields": fields, "note": NOTE}


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def my_profile(request):
    return Response(_profile_payload(_student(request)))


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def profession_card(request, pk):
    student = _student(request)
    prof = services.student_profile(student)
    p = get_object_or_404(Profession, pk=pk)
    card = services.profession_card(p, prof["vector"], prof["accuracy"], student)
    card["roadmap"], card["roadmap_cached"] = get_roadmap(p, prof["vector"], [card["gap"][d] for d in DIMENSIONS], student)
    card["visible_to_companies"] = student.visible_to_companies
    return Response(card)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def predict(request):
    """Stateless: map for a given 8-dim vector (no account needed)."""
    s = VectorSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    vector, acc = s.validated_data["vector"], s.validated_data["accuracy"]
    try:
        top = predict_best_professions(vector, Profession.objects.all())
    except NotEnoughData as e:
        return Response({"detail": str(e)}, status=400)
    items, fields = services.career_map(vector, acc)
    roadmap, cached = get_roadmap(top[0][0], vector, top[0][2])
    return Response({"dimensions": DIMENSIONS, "vector": vector, "map": items, "fields": fields,
                     "roadmap": roadmap, "roadmap_cached": cached, "note": NOTE})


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
