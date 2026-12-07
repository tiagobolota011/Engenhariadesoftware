from datetime import date

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.backlog import services
from apps.backlog.models import BacklogItem, Sprint, Task, TaskStatus, Team
from apps.collaboration.models import Role
from apps.core.api import payload, text
from apps.core.auth_views import display_name
from apps.core.permissions import IsPlanner, IsTeam
from apps.requests.models import Status
from apps.requests.services import bump_version, lock_request, requests_for, workspace_id_of

REQUIRED = "This field is required."
PLANNERS = (Role.PRODUCT_OWNER, Role.PROJECT_MANAGER)


def _int(value) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None


def _date(value) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _team_users(user):
    """Pessoas da equipa do workspace (sem clientes): podem ter ou rever tarefas."""
    return (
        User.objects.filter(membership__workspace_id=workspace_id_of(user), is_active=True)
        .exclude(membership__role=Role.CUSTOMER)
        .select_related("membership")
    )


def _item_data(item) -> dict:
    backlog = getattr(item, "backlog_item", None)
    tasks = list(backlog.tasks.all()) if backlog else []
    return {
        "id": item.id,
        "key": item.key,
        "title": item.title,
        "status": item.status,
        "status_label": item.get_status_display(),
        "votes": item.vote_count,
        "sprint_id": backlog.sprint_id if backlog else None,
        "team_id": backlog.team_id if backlog else None,
        "team": backlog.team.name if backlog and backlog.team else None,
        "position": backlog.position if backlog else 0,
        "tasks": [services.task_data(t) for t in tasks],
    }


class BacklogView(APIView):
    """GET — backlog geral, sprint backlogs, equipas e as minhas tarefas (WF-06)."""

    permission_classes = [IsTeam]

    def get(self, request: Request) -> Response:
        user = request.user
        items = (
            requests_for(user)
            .filter(Q(status__in=services.IN_BACKLOG) | Q(backlog_item__sprint__isnull=False))
            .select_related("backlog_item__team")
            .prefetch_related("backlog_item__tasks__assignee", "backlog_item__tasks__reviewer")
        )
        rows = sorted(
            (_item_data(i) for i in items), key=lambda r: (r["position"], -r["votes"], r["id"])
        )
        sprints = Sprint.objects.filter(workspace_id=workspace_id_of(user))
        teams = Team.objects.filter(workspace_id=workspace_id_of(user)).prefetch_related("members")
        mine = (
            Task.objects.filter(assignee=user, item__request__workspace_id=workspace_id_of(user))
            .exclude(status=TaskStatus.DONE)
            .select_related("item__request", "reviewer", "assignee")
        )
        return Response(
            {
                "backlog": [r for r in rows if r["sprint_id"] is None],
                "sprints": [
                    {
                        "id": s.id,
                        "name": s.name,
                        "start_date": s.start_date.isoformat(),
                        "end_date": s.end_date.isoformat(),
                        "items": [r for r in rows if r["sprint_id"] == s.id],
                    }
                    for s in sprints
                ],
                "teams": [
                    {
                        "id": t.id,
                        "name": t.name,
                        "members": [display_name(m) for m in t.members.all()],
                    }
                    for t in teams
                ],
                "people": [
                    {
                        "id": u.id,
                        "name": display_name(u),
                        "role": u.membership.role,
                        "role_label": u.membership.get_role_display(),
                    }
                    for u in _team_users(user).order_by("first_name", "username")
                ],
                # Contexto completo para quem programa (SCRUM-46).
                "my_tasks": [
                    {
                        **services.task_data(t),
                        "request": {
                            "id": t.item.request.id,
                            "key": t.item.request.key,
                            "title": t.item.request.title,
                            "description": t.item.request.description,
                        },
                    }
                    for t in mine
                ],
                "can_plan": user.membership.role in PLANNERS,
            }
        )


class SprintCreateView(APIView):
    permission_classes = [IsPlanner]

    def post(self, request: Request) -> Response:
        data = payload(request)
        name = text(data.get("name"))
        start, end = _date(data.get("start_date")), _date(data.get("end_date"))
        errors: dict[str, list[str]] = {}
        sprints = Sprint.objects.filter(workspace_id=workspace_id_of(request.user))
        if not name:
            errors["name"] = [REQUIRED]
        elif len(name) > 40:
            errors["name"] = ["Use at most 40 characters."]
        elif sprints.filter(name__iexact=name).exists():
            errors["name"] = ["There is already a sprint with this name."]
        if start is None:
            errors["start_date"] = ["Use a date like 2026-12-31."]
        if end is None:
            errors["end_date"] = ["Use a date like 2026-12-31."]
        elif start and start > end:
            errors["end_date"] = ["The sprint must end after it starts."]
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        sprint = Sprint.objects.create(
            workspace_id=workspace_id_of(request.user), name=name, start_date=start, end_date=end
        )
        return Response({"id": sprint.id}, status=status.HTTP_201_CREATED)


class TeamCreateView(APIView):
    permission_classes = [IsPlanner]

    def post(self, request: Request) -> Response:
        data = payload(request)
        name = text(data.get("name"))
        teams = Team.objects.filter(workspace_id=workspace_id_of(request.user))
        errors: dict[str, list[str]] = {}
        if not name:
            errors["name"] = [REQUIRED]
        elif len(name) > 40:
            errors["name"] = ["Use at most 40 characters."]
        elif teams.filter(name__iexact=name).exists():
            errors["name"] = ["There is already a team with this name."]
        raw = data.get("members") or []
        ids = {_int(m) for m in raw} if isinstance(raw, list) else {None}
        members = list(_team_users(request.user).filter(pk__in=ids))
        if None in ids or len(members) != len(ids):
            errors["members"] = ["Choose team members from this workspace."]
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        team = Team.objects.create(workspace_id=workspace_id_of(request.user), name=name)
        team.members.set(members)
        return Response({"id": team.id}, status=status.HTTP_201_CREATED)


class ItemView(APIView):
    """PATCH — move o pedido para um sprint (ou de volta ao backlog) e atribui a equipa."""

    permission_classes = [IsPlanner]

    @transaction.atomic
    def patch(self, request: Request, request_id: int) -> Response:
        data = payload(request)
        item = lock_request(request.user, request_id)
        if item.status not in services.IN_BACKLOG:
            return Response(
                {"detail": "Only approved, planned or in-progress requests are in the backlog."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        backlog, _ = BacklogItem.objects.get_or_create(request=item)
        workspace = workspace_id_of(request.user)
        errors: dict[str, list[str]] = {}
        changes: list[str] = []
        if "sprint" in data:
            sprint = None
            if data["sprint"] not in (None, ""):
                sprint = Sprint.objects.filter(
                    workspace_id=workspace, pk=_int(data["sprint"])
                ).first()
                if sprint is None:
                    errors["sprint"] = ["Choose a sprint from this workspace."]
            if "sprint" not in errors and sprint != backlog.sprint:
                backlog.sprint = sprint
                changes.append(f"Moved to {sprint.name}" if sprint else "Moved to the backlog")
        if "team" in data:
            team = None
            if data["team"] not in (None, ""):
                team = Team.objects.filter(workspace_id=workspace, pk=_int(data["team"])).first()
                if team is None:
                    errors["team"] = ["Choose a team from this workspace."]
            if "team" not in errors and team != backlog.team:
                backlog.team = team
                changes.append(f"Team → {team.name}" if team else "Team removed")
        if "position" in data:
            position = _int(data["position"])
            if position is None or position < 0:
                errors["position"] = ["Use a whole number from 0."]
            else:
                backlog.position = position
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        backlog.save()
        if changes:
            bump_version(item, request.user, "; ".join(changes))
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskCreateView(APIView):
    """POST — cria uma tarefa ligada ao pedido e atribui-a a um programador."""

    permission_classes = [IsPlanner]

    @transaction.atomic
    def post(self, request: Request, request_id: int) -> Response:
        data = payload(request)
        item = lock_request(request.user, request_id)
        if item.status not in services.IN_BACKLOG:
            return Response(
                {"detail": "Only approved, planned or in-progress requests can get tasks."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        title = text(data.get("title"))
        errors: dict[str, list[str]] = {}
        if not title:
            errors["title"] = [REQUIRED]
        elif len(title) > 120:
            errors["title"] = ["Use at most 120 characters."]
        people = _team_users(request.user)
        assignee = reviewer = None
        if data.get("assignee") not in (None, ""):
            assignee = people.filter(
                pk=_int(data["assignee"]), membership__role=Role.DEVELOPER
            ).first()
            if assignee is None:
                errors["assignee"] = ["Assign the task to a developer of this workspace."]
        if data.get("reviewer") not in (None, ""):
            reviewer = people.filter(pk=_int(data["reviewer"])).first()
            if reviewer is None:
                errors["reviewer"] = ["Choose a reviewer from the team."]
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        backlog, _ = BacklogItem.objects.get_or_create(request=item)
        task = Task.objects.create(item=backlog, title=title, assignee=assignee, reviewer=reviewer)
        bump_version(item, request.user, f"Task added: {title}"[:300])
        return Response(services.task_data(task), status=status.HTTP_201_CREATED)


class TaskView(APIView):
    """PATCH — muda o estado, o responsável ou o revisor de uma tarefa.

    O PO e o gestor mudam tudo; um programador só mexe no estado das tarefas
    em que é responsável ou revisor.
    """

    permission_classes = [IsTeam]

    @transaction.atomic
    def patch(self, request: Request, pk: int) -> Response:
        data = payload(request)
        user = request.user
        found = get_object_or_404(
            Task.objects.select_related("item"),
            pk=pk,
            item__request__workspace_id=workspace_id_of(user),
        )
        item = lock_request(user, found.item.request_id)
        task = Task.objects.select_for_update().get(pk=found.pk)
        if item.status == Status.RELEASED:
            return Response(
                {"detail": "This request is already released; its tasks are closed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        planner = user.membership.role in PLANNERS
        if not planner:
            if user.pk not in (task.assignee_id, task.reviewer_id):
                raise PermissionDenied("Only the assignee or the reviewer can update this task.")
            if "assignee" in data or "reviewer" in data:
                raise PermissionDenied(
                    "Only the Product Owner or the Project Manager can reassign."
                )
        people = _team_users(user)
        errors: dict[str, list[str]] = {}
        if "assignee" in data:
            task.assignee = None
            if data["assignee"] not in (None, ""):
                task.assignee = people.filter(
                    pk=_int(data["assignee"]), membership__role=Role.DEVELOPER
                ).first()
                if task.assignee is None:
                    errors["assignee"] = ["Assign the task to a developer of this workspace."]
        if "reviewer" in data:
            task.reviewer = None
            if data["reviewer"] not in (None, ""):
                task.reviewer = people.filter(pk=_int(data["reviewer"])).first()
                if task.reviewer is None:
                    errors["reviewer"] = ["Choose a reviewer from the team."]
        new_status = data.get("status")
        old_status = task.status
        if new_status not in (None, "", task.status):
            if new_status not in TaskStatus.values:
                errors["status"] = ["Choose To do, In progress, Review or Done."]
            elif new_status == TaskStatus.DONE and (problem := services.can_finish(task)):
                errors["status"] = [problem]
            elif new_status == TaskStatus.DONE and not planner and user.pk != task.reviewer_id:
                # Quem aprova é o revisor; o responsável não fecha a própria tarefa.
                errors["status"] = [
                    "Only the reviewer, the Product Owner or the Project Manager "
                    "can mark a task done."
                ]
            else:
                task.status = new_status
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)
        task.save()
        if task.status != old_status:
            bump_version(item, user, f"Task {task.title}: {task.get_status_display()}"[:300])
            services.sync_request_status(item, user)
        return Response(services.task_data(task))
