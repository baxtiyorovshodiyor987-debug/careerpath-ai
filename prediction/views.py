from rest_framework import generics, permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.models import StudentProfile

from .ai_engine import NotEnoughData, predict_best_professions
from .llm import get_roadmap
from .models import DIMENSIONS, Profession, RoadmapCache, SkillRecord
from .serializers import PredictInputSerializer, ProfessionSerializer, RoadmapSerializer, SkillRecordSerializer


class ProfessionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Profession.objects.all().order_by("category", "title")
    serializer_class = ProfessionSerializer
    permission_classes = [permissions.AllowAny]


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def predict(request):
    s = PredictInputSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    vector, semester = s.validated_data["vector"], s.validated_data["semester"]
    try:
        top = predict_best_professions(vector, Profession.objects.all())
    except NotEnoughData as e:
        return Response({"detail": str(e)}, status=400)
    if not top:
        return Response({"detail": "Kasblar bazasi bo'sh."}, status=503)

    student = None
    if request.user.is_authenticated:
        student = StudentProfile.objects.get_or_create(user=request.user)[0]
        SkillRecord.objects.create(student=student, semester=semester, vector=vector,
                                   top_profession=top[0][0], top_match=top[0][1])
    best, _, best_gap = top[0]
    roadmap, cached = get_roadmap(best, vector, best_gap, student)
    return Response({
        "dimensions": DIMENSIONS,
        "vector": vector,
        "results": [{**ProfessionSerializer(p).data, "match_percentage": pct, "gap": gap} for p, pct, gap in top],
        "roadmap": roadmap,
        "roadmap_cached": cached,
        "note": "Moslik foizi o'xshashlik ko'rsatkichi, ishga joylashish ehtimoli emas.",
    })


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
