from django.contrib.auth.models import User
from rest_framework import serializers

from .models import StudentProfile


class StudentProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = StudentProfile
        fields = ["id", "username", "telegram_id", "full_name", "university", "current_course", "visible_to_companies", "created_at"]
        read_only_fields = ["id", "telegram_id", "created_at"]


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=8, write_only=True)
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    university = serializers.CharField(max_length=200, required=False, allow_blank=True)
    current_course = serializers.IntegerField(min_value=1, max_value=6, required=False, default=1)

    def validate_username(self, v):
        if User.objects.filter(username=v).exists():
            raise serializers.ValidationError("Bu login band.")
        return v

    def create(self, data):
        user = User.objects.create_user(data.pop("username"), password=data.pop("password"))
        StudentProfile.objects.create(user=user, **data)
        return user
