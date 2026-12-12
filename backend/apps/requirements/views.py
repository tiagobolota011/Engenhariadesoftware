from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.backlog.services import tasks_for
from apps.collaboration.models import Role
from apps.core.api import payload, text
from apps.core.auth_views import display_name
from apps.core.permissions import IsProductOwner, IsTeam
from apps.requests.models import Status
from apps.requests.services import bump_version, get_request, lock_request, requests_for
from apps.requirements import services
from apps.requirements.models import AcceptanceCriterion, UserStory

NOT_READY = "Approve the request before writing its user story."


def _comments(item) -> tuple[list[str], str]:
    """Comentários do pedido (texto) e a decisão marcada pelo PO, se houver."""
    comments = list(item.comments.select_related("author").order_by("created_at", "id"))
    decision = next((c.body for c in comments if c.is_decision), "")
    return [f"{display_name(c.author)}: {c.body}" for c in comments], decision


def _request_card(item) -> dict:
    """Resumo do pedido no topo do gerador (WF-07)."""
    try:
        assessment = item.assessment
    except item.__class__.assessment.RelatedObjectDoesNotExist:
        assessment = None
    _, decision = _comments(item)
    return {
        "id": item.id,
        "key": item.key,
        "title": item.title,
        "description": item.description,
        "category": item.category.name,
        "tags": [tag.name for tag in item.tags.all()],
        "status": item.status,
        "status_label": item.get_status_display(),
        "votes": item.vote_count,
        "impact": assessment.impact if assessment else None,
        "effort": assessment.effort if assessment else None,
        "decision": decision,
    }


class StoryListView(APIView):
    """GET — pedidos que já podem ter User Story, com o estado da sua (lista do WF-07)."""

    permission_classes = [IsTeam]

    def get(self, request: Request) -> Response:
        items = (
            requests_for(request.user)
            .filter(Q(status__in=services.CAN_GENERATE) | Q(story__isnull=False))
            .select_related("story")
            .prefetch_related("story__criteria")
            .order_by("-vote_count", "-id")
        )
        return Response(
            [
                {
                    "request": {
                        "id": item.id,
                        "key": item.key,
                        "title": item.title,
                        "status": item.status,
                        "status_label": item.get_status_display(),
                        "votes": item.vote_count,
                    },
                    "story": services.story_data(services.story_of(item)),
                }
                for item in items
            ]
        )


class StoryView(APIView):
    """GET a User Story de um pedido · PUT o PO guarda ou aprova (UC-07, passos 5–8)."""

    permission_classes = [IsTeam]

    def get_permissions(self):
        if self.request.method == "PUT":
            return [IsProductOwner()]
        return super().get_permissions()

    def get(self, request: Request, pk: int) -> Response:
        item = get_request(request.user, pk)
        is_po = request.user.membership.role == Role.PRODUCT_OWNER
        return Response(
            {
                "request": _request_card(item),
                "story": services.story_data(services.story_of(item)),
                "can_edit": is_po and item.status in services.CAN_GENERATE,
            }
        )

    @transaction.atomic
    def put(self, request: Request, pk: int) -> Response:
        data = payload(request)
        item = lock_request(request.user, pk)
        if item.status not in services.CAN_GENERATE:
            return Response({"detail": NOT_READY}, status=status.HTTP_400_BAD_REQUEST)
        story_text = text(data.get("text"))
        raw = data.get("criteria") or []
        approve = data.get("approve") is True
        errors: dict[str, list[str]] = {}
        if not story_text:
            errors["text"] = ["This field is required."]
        elif len(story_text) > 1000:
            errors["text"] = ["Use at most 1000 characters."]
        if not isinstance(raw, list):
            errors["criteria"] = ["Send the criteria as a list."]
            raw = []
        criteria = [text(c) for c in raw if isinstance(c, str) and text(c)]
        if len(criteria) > services.MAX_CRITERIA:
            errors["criteria"] = [f"Use at most {services.MAX_CRITERIA} criteria."]
        elif any(len(c) > 300 for c in criteria):
            errors["criteria"] = ["Each criterion can have at most 300 characters."]
        elif approve and not criteria:
            # Regra de negócio: só se aprova com pelo menos um critério (UC-07, 7a).
            errors["criteria"] = ["Add at least one acceptance criterion before approving."]
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        story = services.story_of(item) or UserStory(request=item)
        story.text = story_text
        story.generated_by_ai = data.get("generated_by_ai") is True
        if approve:
            story.status = UserStory.Status.APPROVED
            story.approved_by = request.user
            story.approved_at = timezone.now()
        else:
            story.status = UserStory.Status.DRAFT
            story.approved_by = None
            story.approved_at = None
        story.save()
        story.criteria.all().delete()
        AcceptanceCriterion.objects.bulk_create(
            AcceptanceCriterion(story=story, text=c, position=i) for i, c in enumerate(criteria)
        )
        action = "approved" if approve else "saved as draft"
        bump_version(
            item, request.user, f"User story {story.key} {action} ({len(criteria)} criteria)"
        )
        return Response(services.story_data(story))


class GenerateStoryView(APIView):
    """POST — rascunho da User Story pelo Claude; não guarda nada (UC-07, passos 3–4)."""

    permission_classes = [IsProductOwner]

    def post(self, request: Request, pk: int) -> Response:
        item = get_request(request.user, pk)
        if item.status not in services.CAN_GENERATE:
            return Response({"detail": NOT_READY}, status=status.HTTP_400_BAD_REQUEST)
        comments, decision = _comments(item)
        draft = services.generate(item, comments, decision)
        if draft is None:
            # Sem IA o PO continua com um formulário para escrever à mão (fluxo 4a).
            return Response({"available": False, **services.template(item)})
        return Response({"available": True, **draft})


# Os pedidos em curso aparecem primeiro na vista de rastreabilidade.
STATUS_ORDER = {Status.IN_PROGRESS: 0, Status.PLANNED: 1, Status.APPROVED: 2, Status.RELEASED: 3}


class TraceabilityView(APIView):
    """GET — cadeia Pedido → User Story → Tarefas com o contexto do cliente (UC-11, WF-08)."""

    permission_classes = [IsTeam]

    def get(self, request: Request) -> Response:
        items = (
            requests_for(request.user)
            .filter(story__isnull=False)
            .select_related("story")
            .prefetch_related("story__criteria")
        )
        rows = []
        for item in items:
            story = item.story
            latest = (
                item.comments.select_related("author__membership")
                .filter(author__membership__role=Role.CUSTOMER)
                .order_by("-created_at", "-id")
                .first()
            )
            rows.append(
                {
                    "request": {
                        "id": item.id,
                        "key": item.key,
                        "title": item.title,
                        "status": item.status,
                        "status_label": item.get_status_display(),
                        "votes": item.vote_count,
                    },
                    "story": services.story_data(story),
                    "latest_customer_comment": {
                        "author_name": display_name(latest.author),
                        "body": latest.body,
                    }
                    if latest
                    else None,
                    # Tarefas do backlog (SCRUM-91) ligadas a este pedido.
                    "tasks": tasks_for(item),
                }
            )
        rows.sort(
            key=lambda r: (STATUS_ORDER.get(r["request"]["status"], 9), -r["request"]["votes"])
        )
        return Response(rows)
