from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.models import StudentProfile
from prediction import services
from prediction.ai_engine import Target, match_percentage, points

from .models import Company, JobOffer, OfferView


class IsVerifiedCompany(permissions.BasePermission):
    message = "Faqat tasdiqlangan kompaniyalar uchun."

    def has_permission(self, request, view):
        c = getattr(request.user, "company", None) if request.user.is_authenticated else None
        return bool(c and c.verified)


class OfferSerializer(serializers.ModelSerializer):
    company = serializers.StringRelatedField()

    class Meta:
        model = JobOffer
        fields = ["id", "company", "category", "title", "quota", "min_probability", "active", "created_at"]
        read_only_fields = ["id", "company", "created_at"]


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def next_offer(request):
    """At most one new offer, only from a field the student is likely to fit; shown once."""
    student = StudentProfile.objects.get_or_create(user=request.user)[0]
    profile = services.load_profile(student)[0]
    if profile.accuracy < 35:
        return Response({"offer": None})
    _, fields = services.career_map(profile)
    seen = OfferView.objects.filter(student=student).values("offer_id")
    for offer in JobOffer.objects.filter(active=True, company__verified=True).exclude(id__in=seen).order_by("-created_at"):
        if fields.get(offer.category, 0) >= offer.min_probability:
            OfferView.objects.create(offer=offer, student=student)
            return Response({"offer": {**OfferSerializer(offer).data, "field_probability": fields[offer.category]}})
    return Response({"offer": None})


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def apply(request, pk):
    view = get_object_or_404(OfferView, offer_id=pk, student__user=request.user)
    view.applied = True
    view.save()
    return Response({"applied": True})


@api_view(["GET", "POST"])
@permission_classes([IsVerifiedCompany])
def company_offers(request):
    company = request.user.company
    if request.method == "POST":
        s = OfferSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(company=company)
        return Response(s.data, status=201)
    return Response(OfferSerializer(company.offers.all(), many=True).data)


@api_view(["GET"])
@permission_classes([IsVerifiedCompany])
def candidates(request):
    """Top students for a field. Names only for those who consented or applied to this company."""
    category = request.query_params.get("category", "")
    profs = [p for p in services.professions() if p.category == category]
    if not profs:
        return Response({"detail": "Soha topilmadi."}, status=400)
    applied = set(OfferView.objects.filter(offer__company=request.user.company, applied=True).values_list("student_id", flat=True))
    rows = []
    targets = [(p, Target.of(p)) for p in profs]
    for profile, student in services.latest_profiles().values():
        match, best = max(((match_percentage(profile, t), p) for p, t in targets), key=lambda x: x[0])
        pts = points(match)
        open_ = student.visible_to_companies or student.id in applied
        rows.append({"points": pts, "profession": best.title, "applied": student.id in applied,
                     "name": student.full_name if open_ else None,
                     "university": student.university if open_ else None,
                     "contact": student.telegram_id if open_ else None})
    rows.sort(key=lambda r: -r["points"])
    return Response({"category": category, "total": len(rows), "candidates": rows[:50]})
