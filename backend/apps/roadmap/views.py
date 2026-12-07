from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.collaboration.models import Role
from apps.core.api import payload, text
from apps.core.permissions import IsPlanner, IsTeam
from apps.requests.services import bump_version, lock_request, requests_for, workspace_id_of
from apps.roadmap import services
from apps.roadmap.models import Milestone, PlannedFeature, Release

REQUIRED = "This field is required."


def _date(value) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _releases(user):
    return Release.objects.filter(workspace_id=workspace_id_of(user))


def _feature(user, request_id) -> PlannedFeature:
    return get_object_or_404(
        PlannedFeature.objects.select_related("release"),
        request_id=request_id,
        release__workspace_id=workspace_id_of(user),
    )


class WritePermission:
    """Leitura para a equipa; escrita só para o PO e o gestor de projeto."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsTeam()]
        return [IsPlanner()]


class RoadmapView(WritePermission, APIView):
    """GET — timeline do WF-09 · POST — cria uma release (UC-04, passo 3)."""

    def get(self, request: Request) -> Response:
        releases = list(
            _releases(request.user).prefetch_related(
                "milestones", "features__request", "features__depends_on"
            )
        )
        release_of = {f.request_id: r for r in releases for f in r.features.all()}
        unplanned = requests_for(request.user).filter(
            status__in=services.CAN_PLAN, planned__isnull=True
        )
        return Response(
            {
                "releases": [services.release_data(r, release_of) for r in releases],
                "unplanned": [
                    {
                        "id": i.id,
                        "key": i.key,
                        "title": i.title,
                        "status_label": i.get_status_display(),
                    }
                    for i in unplanned.order_by("-vote_count", "id")
                ],
                "can_edit": request.user.membership.role
                in (Role.PRODUCT_OWNER, Role.PROJECT_MANAGER),
            }
        )

    def post(self, request: Request) -> Response:
        data = payload(request)
        name = text(data.get("name"))
        start, end = _date(data.get("start_date")), _date(data.get("release_date"))
        errors: dict[str, list[str]] = {}
        if not name:
            errors["name"] = [REQUIRED]
        elif len(name) > 40:
            errors["name"] = ["Use at most 40 characters."]
        elif _releases(request.user).filter(name__iexact=name).exists():
            errors["name"] = ["There is already a release with this name."]
        if start is None:
            errors["start_date"] = ["Use a date like 2026-12-31."]
        if end is None:
            errors["release_date"] = ["Use a date like 2026-12-31."]
        elif end < timezone.localdate():
            # UC-04, fluxo 3a: a data da release não pode estar no passado.
            errors["release_date"] = ["The release date cannot be in the past."]
        elif start and start > end:
            errors["start_date"] = ["The start must be before the release date."]
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        release = Release.objects.create(
            workspace_id=workspace_id_of(request.user),
            name=name,
            start_date=start,
            release_date=end,
        )
        return Response({"id": release.id, "name": release.name}, status=status.HTTP_201_CREATED)


class MilestoneView(APIView):
    """POST — acrescenta um milestone a uma release."""

    permission_classes = [IsPlanner]

    def post(self, request: Request, pk: int) -> Response:
        release = get_object_or_404(_releases(request.user), pk=pk)
        data = payload(request)
        name, when = text(data.get("name")), _date(data.get("date"))
        errors: dict[str, list[str]] = {}
        if not name:
            errors["name"] = [REQUIRED]
        elif len(name) > 80:
            errors["name"] = ["Use at most 80 characters."]
        if when is None:
            errors["date"] = ["Use a date like 2026-12-31."]
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        milestone = Milestone.objects.create(release=release, name=name, date=when)
        return Response({"id": milestone.id}, status=status.HTTP_201_CREATED)


class FeatureView(APIView):
    """POST — põe um pedido numa release (UC-04, passo 4)."""

    permission_classes = [IsPlanner]

    @transaction.atomic
    def post(self, request: Request, pk: int) -> Response:
        release = get_object_or_404(_releases(request.user), pk=pk)
        request_id = _int(payload(request).get("request"))
        if request_id is None:
            return Response({"request": [REQUIRED]}, status=status.HTTP_400_BAD_REQUEST)
        item = lock_request(request.user, request_id)
        if item.status not in services.CAN_PLAN:
            return Response(
                {"request": ["Only approved requests can be planned in a release."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        services.plan(item, release, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlannedFeatureView(APIView):
    """PATCH — muda a dependência · DELETE — tira o pedido da release."""

    permission_classes = [IsPlanner]

    @transaction.atomic
    def patch(self, request: Request, request_id: int) -> Response:
        feature = _feature(request.user, request_id)
        raw = payload(request).get("depends_on")
        dependency = None
        if raw not in (None, ""):
            dependency = requests_for(request.user).filter(pk=_int(raw)).first()
            if dependency is None:
                return Response(
                    {"depends_on": ["Choose a request from this workspace."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            # Regra de negócio: uma dependência não pode criar um ciclo.
            if services.creates_cycle(feature.request, dependency):
                return Response(
                    {"depends_on": ["This dependency would create a cycle."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        feature.depends_on = dependency
        feature.save(update_fields=["depends_on"])
        summary = f"Depends on {dependency.key}" if dependency else "Dependency removed"
        bump_version(feature.request, request.user, summary)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @transaction.atomic
    def delete(self, request: Request, request_id: int) -> Response:
        feature = _feature(request.user, request_id)
        name = feature.release.name
        item = feature.request
        feature.delete()
        bump_version(item, request.user, f"Removed from release {name}")
        return Response(status=status.HTTP_204_NO_CONTENT)


def _int(value) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None
