from datetime import date

from django.utils import timezone
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from coach.advisor import build_daily_advice
from coach.serializers import DailyAdviceSerializer


class DailyAdviceView(APIView):
    def get(self, request: Request) -> Response:
        today = timezone.localdate()
        raw_date = request.query_params.get("date")

        if raw_date is None:
            target_date = today
        else:
            try:
                target_date = date.fromisoformat(raw_date)
            except ValueError as exc:
                raise DRFValidationError({"date": ["Неверный формат даты. Используйте YYYY-MM-DD."]}) from exc

            if target_date > today:
                raise DRFValidationError({"date": ["Нельзя запрашивать совет на будущую дату."]})

        advice = build_daily_advice(request.user, target_date)
        serializer = DailyAdviceSerializer(advice)
        return Response(serializer.data)
