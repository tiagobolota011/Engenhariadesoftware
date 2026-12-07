"""Regras do backlog (UC-05, UC-11): o estado das tarefas faz avançar o estado do pedido."""

from apps.backlog.models import Task, TaskStatus
from apps.collaboration.notifications import notify_status_change
from apps.core.auth_views import display_name
from apps.requests.models import Status
from apps.requests.services import bump_version

# Pedidos que entram no backlog geral.
IN_BACKLOG = [Status.APPROVED, Status.PLANNED, Status.IN_PROGRESS]
STARTED = {TaskStatus.IN_PROGRESS, TaskStatus.REVIEW, TaskStatus.DONE}


def can_finish(task: Task) -> str:
    """Mensagem de erro se a tarefa ainda não pode passar a Done; vazio se pode."""
    if task.status != TaskStatus.REVIEW:
        return "A task can only be marked done from Review."
    if task.reviewer_id is None or task.reviewer_id == task.assignee_id:
        return "A task needs a reviewer other than its assignee before it is done."
    return ""


def _advance(item, actor, to: str) -> None:
    """Um passo de estado, com versão no histórico e notificação ao autor."""
    item.status = to
    item.save(update_fields=["status", "updated_at"])
    label = f"Status → {Status(to).label}"
    bump_version(item, actor, f"{label} (backlog)", public=label)
    notify_status_change(item, actor)


def sync_request_status(item, actor) -> None:
    """Primeira tarefa iniciada → In progress; todas as tarefas Done → Released.

    As transições são de um passo, por isso um pedido ainda aprovado (fora do roadmap)
    passa primeiro por Planned.
    """
    statuses = list(Task.objects.filter(item__request=item).values_list("status", flat=True))
    if not any(s in STARTED for s in statuses):
        return
    if item.status == Status.APPROVED:
        _advance(item, actor, Status.PLANNED)
    if item.status == Status.PLANNED:
        _advance(item, actor, Status.IN_PROGRESS)
    if item.status == Status.IN_PROGRESS and all(s == TaskStatus.DONE for s in statuses):
        _advance(item, actor, Status.RELEASED)


def task_data(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "status": task.status,
        "status_label": task.get_status_display(),
        "assignee": display_name(task.assignee) if task.assignee else None,
        "assignee_id": task.assignee_id,
        "reviewer": display_name(task.reviewer) if task.reviewer else None,
        "reviewer_id": task.reviewer_id,
    }


def tasks_for(item) -> list[dict]:
    """Tarefas de um pedido, para a Traceability (SCRUM-93)."""
    tasks = Task.objects.filter(item__request=item).select_related("assignee")
    return [
        {
            "id": t.id,
            "title": t.title,
            "status": t.status,
            "assignee": display_name(t.assignee) if t.assignee else None,
        }
        for t in tasks
    ]
