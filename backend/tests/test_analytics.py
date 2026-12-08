"""Dashboard de métricas (UC-06, SCRUM-95): contagens, tempos e permissões."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.backlog.models import BacklogItem, Task, Team
from apps.requests.models import Category, RequestVersion, Status
from apps.requests.services import bump_version
from apps.roadmap.models import PlannedFeature, Release

URL = "/api/analytics/"


def move(item, actor, *steps):
    """Faz o pedido passar pelos estados indicados, como o PO faria (com histórico)."""
    for status in steps:
        item.status = status
        item.save()
        bump_version(item, actor, f"Status → {Status(status).label}")


def backdate(item, created_days_ago: int, **steps_days_ago):
    """Muda as datas: criação e cada passo de estado (ex.: released=1)."""
    now = timezone.now()
    type(item).objects.filter(pk=item.pk).update(created_at=now - timedelta(days=created_days_ago))
    for status, days in steps_days_ago.items():
        RequestVersion.objects.filter(
            request=item, summary__startswith=f"Status → {Status(status).label}"
        ).update(created_at=now - timedelta(days=days))


@pytest.mark.parametrize("role", ["customer", "developer"])
def test_only_po_and_pm_see_the_dashboard(login, request, role):
    user = request.getfixturevalue(role)
    assert login(user).get(URL).status_code == 403


@pytest.mark.parametrize("role", ["po", "pm"])
def test_po_and_pm_see_the_dashboard(login, request, role):
    assert login(request.getfixturevalue(role)).get(URL).status_code == 200


def test_anonymous_cannot_see_the_dashboard(api):
    assert api.get(URL).status_code == 403


def test_counts_by_status_and_category(login, po, workspace, make_request):
    billing = Category.objects.create(workspace=workspace, name="Billing")
    make_request(title="A")
    move(make_request(title="B"), po, "under_review", "approved")
    move(make_request(title="C", category=billing), po, "under_review", "rejected")

    data = login(po).get(URL).data
    by_status = {row["status"]: row["count"] for row in data["by_status"]}
    assert by_status["submitted"] == 1
    assert by_status["approved"] == 1
    assert by_status["rejected"] == 1
    assert by_status["released"] == 0
    assert data["total"] == 3
    assert {row["name"]: row["count"] for row in data["by_category"]} == {
        "Billing": 1,
        "Ordering": 2,
    }


def test_approved_counts_everything_that_passed_approval(login, po, make_request):
    move(make_request(title="A"), po, "under_review", "approved")
    move(make_request(title="B"), po, "under_review", "approved", "planned", "in_progress")
    move(make_request(title="C"), po, "under_review", "rejected")
    make_request(title="D")

    assert login(po).get(URL).data["decisions"] == {"approved": 2, "rejected": 1}


def test_lead_and_cycle_time(login, po, make_request):
    steps = ("under_review", "approved", "planned", "in_progress", "released")
    fast, slow = make_request(title="fast"), make_request(title="slow")
    move(fast, po, *steps)
    move(slow, po, *steps)
    # rápido: submetido há 10 dias, começado há 4, entregue há 2 → lead 8, cycle 2
    backdate(fast, 10, in_progress=4, released=2)
    # lento: submetido há 20 dias, começado há 9, entregue há 1 → lead 19, cycle 8
    backdate(slow, 20, in_progress=9, released=1)
    # Ainda não entregue: não conta para os tempos.
    move(make_request(title="open"), po, "under_review", "approved", "planned", "in_progress")

    data = login(po).get(URL).data
    assert data["lead_time"] == {"average": 13.5, "median": 13.5, "count": 2}
    assert data["cycle_time"] == {"average": 5.0, "median": 5.0, "count": 2}


def test_times_are_empty_without_released_requests(login, po, make_request):
    make_request()
    data = login(po).get(URL).data
    assert data["lead_time"] == {"average": None, "median": None, "count": 0}


def test_released_per_week_covers_the_last_eight_weeks(login, po, make_request):
    steps = ("under_review", "approved", "planned", "in_progress", "released")
    for title, days in (("a", 0), ("b", 0), ("c", 21), ("d", 200)):
        item = make_request(title=title)
        move(item, po, *steps)
        backdate(item, days + 5, in_progress=days + 1, released=days)

    weeks = login(po).get(URL).data["released_per_week"]
    assert len(weeks) == 8
    assert weeks[-1]["count"] == 2  # esta semana
    assert sum(w["count"] for w in weeks) == 3  # o de há 200 dias fica de fora
    monday = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
    assert weeks[-1]["week"] == monday.isoformat()


def test_team_load_counts_open_tasks(login, pm, workspace, make_request):
    alpha = Team.objects.create(workspace=workspace, name="Team Alpha")
    Team.objects.create(workspace=workspace, name="Team Beta")
    item = BacklogItem.objects.create(request=make_request(), team=alpha)
    for status in ("todo", "in_progress", "review", "done"):
        Task.objects.create(item=item, title=status, status=status)

    load = login(pm).get(URL).data["team_load"]
    assert load == [{"team": "Team Alpha", "open_tasks": 3}, {"team": "Team Beta", "open_tasks": 0}]


def test_features_per_release_and_roadmap_progress(login, pm, po, workspace, make_request):
    today = timezone.localdate()
    v1 = Release.objects.create(
        workspace=workspace, name="v1", start_date=today, release_date=today + timedelta(days=10)
    )
    v2 = Release.objects.create(
        workspace=workspace, name="v2", start_date=today, release_date=today + timedelta(days=40)
    )
    done = make_request(title="done")
    move(done, po, "under_review", "approved", "planned", "in_progress", "released")
    PlannedFeature.objects.create(request=done, release=v1)
    PlannedFeature.objects.create(request=make_request(title="open"), release=v1)
    PlannedFeature.objects.create(request=make_request(title="later"), release=v2)

    data = login(pm).get(URL).data
    assert data["releases"] == [
        {
            "name": "v1",
            "release_date": v1.release_date.isoformat(),
            "features": 2,
            "released": 1,
            "progress": 50,
        },
        {
            "name": "v2",
            "release_date": v2.release_date.isoformat(),
            "features": 1,
            "released": 0,
            "progress": 0,
        },
    ]
    assert data["roadmap_progress"] == 33


def test_other_workspaces_do_not_count(login, po, outsider, make_request):
    make_request()
    data = login(outsider).get(URL).data
    assert data["total"] == 0
    assert data["by_category"] == []
