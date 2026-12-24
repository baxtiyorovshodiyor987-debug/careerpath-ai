from rest_framework import serializers

from .ai_engine import validate_vector
from .models import Profession, RoadmapCache, SkillRecord
from .skills import IDS


class ProfessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profession
        fields = ["id", "title", "title_ru", "title_en", "category", "description", "ideal_vector", "onet_code",
                  "holland", "job_zone", "required_skills", "salary_min", "salary_max",
                  "learn_months", "skills", "course_url"]


class VectorSerializer(serializers.Serializer):
    vector = serializers.ListField(child=serializers.FloatField())
    interests = serializers.ListField(child=serializers.FloatField(min_value=-3, max_value=3), min_length=6, max_length=6,
                                      required=False, help_text="RIASEC, 0 = o'rtacha")
    skills = serializers.ListField(child=serializers.ChoiceField(choices=sorted(IDS)), required=False)

    def validate_vector(self, v):
        try:
            return validate_vector(v)
        except ValueError as e:
            raise serializers.ValidationError(str(e))


class SourceInputSerializer(serializers.Serializer):
    consent = serializers.BooleanField()
    data = serializers.JSONField()

    def validate_consent(self, v):
        if not v:
            raise serializers.ValidationError("Ma'lumotdan foydalanishga rozilik kerak.")
        return v


class SkillRecordSerializer(serializers.ModelSerializer):
    top_profession = serializers.StringRelatedField()

    class Meta:
        model = SkillRecord
        fields = ["id", "semester", "vector", "accuracy", "top_profession", "top_match", "created_at"]


class RoadmapSerializer(serializers.ModelSerializer):
    profession = serializers.StringRelatedField()

    class Meta:
        model = RoadmapCache
        fields = ["profession", "roadmap_text", "source", "updated_at"]
