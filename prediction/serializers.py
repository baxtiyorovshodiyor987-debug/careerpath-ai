from rest_framework import serializers

from .ai_engine import validate_vector
from .models import Profession, RoadmapCache, SkillRecord


class ProfessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profession
        fields = ["id", "title", "category", "description", "ideal_vector", "salary_range", "course_url"]


class PredictInputSerializer(serializers.Serializer):
    vector = serializers.ListField(child=serializers.FloatField())
    semester = serializers.IntegerField(min_value=1, max_value=12, default=1)

    def validate_vector(self, v):
        try:
            return validate_vector(v)
        except ValueError as e:
            raise serializers.ValidationError(str(e))


class SkillRecordSerializer(serializers.ModelSerializer):
    top_profession = serializers.StringRelatedField()

    class Meta:
        model = SkillRecord
        fields = ["id", "semester", "vector", "top_profession", "top_match", "created_at"]


class RoadmapSerializer(serializers.ModelSerializer):
    profession = serializers.StringRelatedField()

    class Meta:
        model = RoadmapCache
        fields = ["profession", "roadmap_text", "source", "updated_at"]
