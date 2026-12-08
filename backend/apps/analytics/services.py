"""Métricas do dashboard (UC-06), calculadas a partir dos dados que já existem.

Só leitura: não há modelos próprios. As datas das mudanças de estado vêm do
histórico dos pedidos (RequestVersion), onde cada mudança fica como "Status → <Label>".
"""

from datetime import timedelta
from statistics import mean, median

from django.db.models import Count, Q
from django.utils import timezone

from apps.backlog.models import TaskStatus, Team
from apps.requests.models import FeatureRequest, RequestVersion, Status
from apps.roadmap.models import Release

PREFIX = "Status → "
LABEL_TO_STATUS = {label: value for value, label in Status.choices}
# Um pedido nestes estados passou obrigatoriamente pela aprovação (transições de um passo).
APPROVED_OR_LATER = [Status.APPROVED, Status.PLANNED, Status.IN_PROGRESS, Status.RELEASED]
WEEKS = 8


def status_dates(workspace_id: int) -> dict[int, dict[str, object]]:
    """Para cada pedido, a primeira data em que entrou em cada estado."""
    rows = (
        RequestVersion.objects.filter(
            request__workspace_id=workspace_id, summary__startswith=PREFIX
        )
        .order_by("created_at", "id")
        .values_list("request_id", "summary", "created_at")
    )
    dates: dict[int, dict[str, object]] = {}
    for request_id, summary, created_at in rows:
        # "Status → Planned (v2.3)" → "Planned"
        label = summary[len(PREFIX) :].split(" (")[0].strip()
        if status := LABEL_TO_STATUS.get(label):
            dates.setdefault(request_id, {}).setdefault(status, created_at)
    return dates


def summary_of(days: list[float]) -> dict:
    if not days:
        return {"average": None, "median": None, "count": 0}
    return {"average": round(mean(days), 1), "median": round(median(days), 1), "count": len(days)}


def _days(start, end) -> float:
    return (end - start).total_seconds() / 86400


def dashboard(workspace_id: int) -> dict:
    requests = FeatureRequest.objects.filter(workspace_id=workspace_id)
    counts = dict(requests.values_list("status").annotate(n=Count("id")))
    by_category = (
        requests.values("category__name").annotate(n=Count("id")).order_by("category__name")
    )

    # Tempos dos pedidos entregues: lead (submissão → released), cycle (in progress → released).
    dates = status_dates(workspace_id)
    created = dict(requests.values_list("id", "created_at"))
    lead, cycle, released_on = [], [], []
    for request_id, steps in dates.items():
        released = steps.get(Status.RELEASED)
        if released is None or request_id not in created:
            continue
        released_on.append(timezone.localdate(released))
        lead.append(_days(created[request_id], released))
        if started := steps.get(Status.IN_PROGRESS):
            cycle.append(_days(started, released))

    # Pedidos entregues por semana (segunda a domingo), das mais antigas para a atual.
    today = timezone.localdate()
    this_monday = today - timedelta(days=today.weekday())
    weeks = []
    for back in range(WEEKS - 1, -1, -1):
        start = this_monday - timedelta(weeks=back)
        count = sum(1 for day in released_on if start <= day < start + timedelta(days=7))
        weeks.append({"week": start.isoformat(), "count": count})

    # Carga por equipa: tarefas que ainda não estão Done.
    teams = Team.objects.filter(workspace_id=workspace_id).annotate(
        open=Count("items__tasks", filter=~Q(items__tasks__status=TaskStatus.DONE))
    )

    releases = Release.objects.filter(workspace_id=workspace_id).annotate(
        total=Count("features"),
        done=Count("features", filter=Q(features__request__status=Status.RELEASED)),
    )
    release_rows = [
        {
            "name": r.name,
            "release_date": r.release_date.isoformat(),
            "features": r.total,
            "released": r.done,
            "progress": round(100 * r.done / r.total) if r.total else 0,
        }
        for r in releases
    ]
    planned = sum(r["features"] for r in release_rows)
    delivered = sum(r["released"] for r in release_rows)

    return {
        "total": sum(counts.values()),
        "by_status": [
            {"status": value, "label": label, "count": counts.get(value, 0)}
            for value, label in Status.choices
        ],
        "by_category": [{"name": r["category__name"], "count": r["n"]} for r in by_category],
        "decisions": {
            "approved": sum(counts.get(s, 0) for s in APPROVED_OR_LATER),
            "rejected": counts.get(Status.REJECTED, 0),
        },
        "lead_time": summary_of(lead),
        "cycle_time": summary_of(cycle),
        "released_per_week": weeks,
        "team_load": [{"team": t.name, "open_tasks": t.open} for t in teams],
        "releases": release_rows,
        "roadmap_progress": round(100 * delivered / planned) if planned else 0,
    }
