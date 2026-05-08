from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(max_length=256)
    finish = serializers.CharField(max_length=256)
    mpg = serializers.FloatField(default=10.0, min_value=1.0)
    max_range = serializers.FloatField(default=500.0, min_value=50.0)
