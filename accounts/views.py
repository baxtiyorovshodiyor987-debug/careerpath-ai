import secrets

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from rest_framework import generics, permissions, status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import StudentProfile
from .serializers import RegisterSerializer, StudentProfileSerializer
from .telegram import verify_init_data


def _token(user):
    return Token.objects.get_or_create(user=user)[0].key


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def register(request):
    s = RegisterSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    user = s.save()
    return Response({"token": _token(user)}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def login(request):
    user = authenticate(username=request.data.get("username"), password=request.data.get("password"))
    if not user:
        return Response({"detail": "Login yoki parol noto'g'ri."}, status=400)
    return Response({"token": _token(user)})


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def telegram_login(request):
    tg = verify_init_data(request.data.get("init_data", ""), settings.TELEGRAM_BOT_TOKEN)
    if not tg or "id" not in tg:
        return Response({"detail": "Telegram ma'lumoti tasdiqlanmadi."}, status=403)
    profile = StudentProfile.objects.filter(telegram_id=tg["id"]).first()
    if not profile:
        user = User.objects.create_user(f"tg_{tg['id']}")
        user.set_unusable_password()
        user.save()
        name = " ".join(filter(None, [tg.get("first_name"), tg.get("last_name")]))
        profile = StudentProfile.objects.create(user=user, telegram_id=tg["id"], full_name=name)
    return Response({"token": _token(profile.user)})


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def guest(request):
    """Web demo without Telegram: an anonymous account kept in the browser."""
    user = User.objects.create_user(f"guest_{User.objects.count() + 1}_{secrets.token_hex(3)}")
    user.set_unusable_password()
    user.save()
    StudentProfile.objects.create(user=user, full_name=str(request.data.get("full_name", ""))[:150])
    return Response({"token": _token(user)}, status=status.HTTP_201_CREATED)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = StudentProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return StudentProfile.objects.get_or_create(user=self.request.user)[0]
