from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.services import dashboard
from apps.core.permissions import IsPlanner
from apps.requests.services import workspace_id_of


class DashboardView(APIView):
    """GET — métricas do workspace para o PO e o gestor de projeto (UC-06, WF-10/11)."""

    permission_classes = [IsPlanner]

    def get(self, request: Request) -> Response:
        return Response(dashboard(workspace_id_of(request.user)))
