"""Backlog, sprints, equipas e tarefas (SCRUM-91 · UC-05, UC-11)."""

from datetime import date

import pytest

from apps.backlog.models import BacklogItem, Sprint, Task, Team
from apps.backlog.services import tasks_for
from apps.collaboration.models import Notification


@pytest.fixture
def sprint(workspace):
    return Sprint.objects.create(
        workspace=workspace,
        name="Sprint 12",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 14),
    )


@pytest.fixture
def team(workspace, developer):
    team = Team.objects.create(workspace=workspace, name="Team Alpha")
    team.members.add(developer)
    return team


@pytest.fixture
def with_status(make_request):
    def _make(title, status):
        item = make_request(title=title)
        item.status = status
        item.save()
        return item

    return _make


@pytest.fixture
def task(with_status, developer, po):
    """Pedido planeado com uma tarefa da Catarina, revista pelo PO."""

    def _make(status="todo", request_status="planned", reviewer=po):
        item = with_status("Delivery time slots", request_status)
        backlog = BacklogItem.objects.create(request=item)
        return Task.objects.create(
            item=backlog, title="Slot picker", assignee=developer, reviewer=reviewer, status=status
        )

    return _make


def test_backlog_lists_only_requests_ready_for_work(login, po, with_status):
    for title, status in [
        ("A", "submitted"),
        ("B", "under_review"),
        ("C", "approved"),
        ("D", "planned"),
        ("E", "in_progress"),
        ("F", "released"),
        ("G", "rejected"),
    ]:
        with_status(title, status)
    data = login(po).get("/api/backlog/").json()
    assert sorted(r["title"] for r in data["backlog"]) == ["C", "D", "E"]
    assert data["can_plan"] is True


def test_customers_cannot_see_the_backlog(login, customer):
    assert login(customer).get("/api/backlog/").status_code == 403


def test_pm_moves_item_to_sprint_and_assigns_team(login, pm, with_status, sprint, team):
    item = with_status("C", "approved")
    url = f"/api/backlog/items/{item.id}/"
    response = login(pm).patch(url, {"sprint": sprint.id, "team": team.id}, format="json")
    assert response.status_code == 204
    data = login(pm).get("/api/backlog/").json()
    assert data["backlog"] == []
    [row] = data["sprints"][0]["items"]
    assert (row["key"], row["team"]) == (item.key, "Team Alpha")
    item.refresh_from_db()
    assert item.versions.first().summary == "Moved to Sprint 12; Team → Team Alpha"
    # De volta ao backlog geral.
    login(pm).patch(url, {"sprint": None}, format="json")
    assert [r["id"] for r in login(pm).get("/api/backlog/").json()["backlog"]] == [item.id]


def test_developer_cannot_plan_the_sprint(login, developer, with_status, sprint):
    item = with_status("C", "approved")
    url = f"/api/backlog/items/{item.id}/"
    assert login(developer).patch(url, {"sprint": sprint.id}, format="json").status_code == 403


def test_sprint_from_another_workspace_is_rejected(login, po, with_status, other_workspace):
    item = with_status("C", "approved")
    foreign = Sprint.objects.create(
        workspace=other_workspace,
        name="X",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 2),
    )
    response = login(po).patch(
        f"/api/backlog/items/{item.id}/", {"sprint": foreign.id}, format="json"
    )
    assert response.status_code == 400
    assert "sprint" in response.json()


def test_requests_not_ready_cannot_enter_a_sprint(login, po, with_status, sprint):
    item = with_status("B", "under_review")
    url = f"/api/backlog/items/{item.id}/"
    assert login(po).patch(url, {"sprint": sprint.id}, format="json").status_code == 400


def test_create_sprint_and_team(login, po, developer):
    api = login(po)
    sprint = {"name": "Sprint 13", "start_date": "2026-12-15", "end_date": "2026-12-28"}
    assert api.post("/api/backlog/sprints/", sprint, format="json").status_code == 201
    assert api.post("/api/backlog/sprints/", sprint, format="json").status_code == 400
    backwards = {"name": "Bad", "start_date": "2026-12-28", "end_date": "2026-12-15"}
    assert "end_date" in api.post("/api/backlog/sprints/", backwards, format="json").json()
    team = {"name": "Team Beta", "members": [developer.id]}
    assert api.post("/api/backlog/teams/", team, format="json").status_code == 201
    teams = api.get("/api/backlog/").json()["teams"]
    assert teams == [{"id": teams[0]["id"], "name": "Team Beta", "members": ["Catarina Reis"]}]


def test_team_members_must_be_from_the_team(login, po, customer, outsider):
    for member in (customer, outsider):
        body = {"name": "T", "members": [member.id]}
        assert login(po).post("/api/backlog/teams/", body, format="json").status_code == 400


def test_tasks_are_assigned_to_developers(login, po, developer, customer, with_status):
    item = with_status("C", "approved")
    url = f"/api/backlog/items/{item.id}/tasks/"
    bad = login(po).post(url, {"title": "API", "assignee": customer.id}, format="json")
    assert bad.status_code == 400
    good = login(po).post(
        url, {"title": "API", "assignee": developer.id, "reviewer": po.id}, format="json"
    )
    assert good.status_code == 201
    assert (good.json()["assignee"], good.json()["reviewer"]) == ("Catarina Reis", "Rui Almeida")
    assert login(po).post(url, {"title": " "}, format="json").status_code == 400


def test_developer_sees_assigned_tasks_with_context(login, developer, task):
    created = task()
    [mine] = login(developer).get("/api/backlog/").json()["my_tasks"]
    assert mine["id"] == created.id
    assert mine["request"]["title"] == "Delivery time slots"
    assert mine["request"]["description"] == "Choose a delivery date and time."


def test_starting_the_first_task_moves_planned_request_to_in_progress(
    login, developer, customer, task
):
    created = task()
    response = login(developer).patch(
        f"/api/backlog/tasks/{created.id}/", {"status": "in_progress"}, format="json"
    )
    assert response.status_code == 200
    item = created.item.request
    item.refresh_from_db()
    assert item.status == "in_progress"
    assert item.versions.first().public_summary == "Status → In progress"
    assert Notification.objects.filter(recipient=customer, kind="status").count() == 1


def test_approved_request_passes_through_planned(login, developer, task):
    created = task(request_status="approved")
    login(developer).patch(
        f"/api/backlog/tasks/{created.id}/", {"status": "in_progress"}, format="json"
    )
    item = created.item.request
    item.refresh_from_db()
    assert item.status == "in_progress"
    public = [v.public_summary for v in item.versions.all() if v.public_summary]
    assert public[:2] == ["Status → In progress", "Status → Planned"]


def test_done_only_from_review_with_another_reviewer(login, po, developer, task):
    created = task(status="in_progress", request_status="in_progress")
    url = f"/api/backlog/tasks/{created.id}/"
    api = login(developer)
    early = api.patch(url, {"status": "done"}, format="json")
    assert early.status_code == 400
    assert early.json()["status"] == ["A task can only be marked done from Review."]
    assert api.patch(url, {"status": "review"}, format="json").status_code == 200
    # A Catarina não pode rever a própria tarefa.
    login(po).patch(url, {"reviewer": developer.id}, format="json")
    selfish = api.patch(url, {"status": "done"}, format="json")
    assert selfish.status_code == 400
    login(po).patch(url, {"reviewer": po.id}, format="json")
    assert login(po).patch(url, {"status": "done"}, format="json").status_code == 200


def test_assignee_cannot_mark_own_task_done(login, make_user, developer, task):
    from apps.collaboration.models import Role

    reviewer = make_user("joao", Role.DEVELOPER)
    created = task(status="review", request_status="in_progress", reviewer=reviewer)
    url = f"/api/backlog/tasks/{created.id}/"
    own = login(developer).patch(url, {"status": "done"}, format="json")
    assert own.status_code == 400
    assert own.json()["status"] == [
        "Only the reviewer, the Product Owner or the Project Manager can mark a task done."
    ]
    assert login(reviewer).patch(url, {"status": "done"}, format="json").status_code == 200


def test_all_tasks_done_releases_the_request(login, po, developer, task):
    created = task(status="review", request_status="in_progress")
    other = Task.objects.create(
        item=created.item, title="Emails", assignee=developer, status="todo"
    )
    api = login(po)
    api.patch(f"/api/backlog/tasks/{created.id}/", {"status": "done"}, format="json")
    item = created.item.request
    item.refresh_from_db()
    assert item.status == "in_progress"
    api.patch(f"/api/backlog/tasks/{other.id}/", {"status": "review"}, format="json")
    api.patch(f"/api/backlog/tasks/{other.id}/", {"reviewer": po.id}, format="json")
    api.patch(f"/api/backlog/tasks/{other.id}/", {"status": "done"}, format="json")
    item.refresh_from_db()
    assert item.status == "released"
    assert login(po).get("/api/backlog/").json()["backlog"] == []


def test_only_assignee_or_reviewer_update_and_only_planners_reassign(
    login, make_user, developer, task
):
    from apps.collaboration.models import Role

    created = task()
    url = f"/api/backlog/tasks/{created.id}/"
    stranger = make_user("joao", Role.DEVELOPER)
    assert login(stranger).patch(url, {"status": "in_progress"}, format="json").status_code == 403
    assert login(developer).patch(url, {"assignee": stranger.id}, format="json").status_code == 403


def test_tasks_of_another_workspace_are_hidden(login, outsider, task):
    created = task()
    url = f"/api/backlog/tasks/{created.id}/"
    assert login(outsider).patch(url, {"status": "in_progress"}, format="json").status_code == 404


def test_tasks_for_traceability(task, developer):
    created = task()
    assert tasks_for(created.item.request) == [
        {"id": created.id, "title": "Slot picker", "status": "todo", "assignee": "Catarina Reis"}
    ]


def test_tasks_of_a_released_request_are_closed(login, po, task):
    created = task(status="done", request_status="released")
    url = f"/api/backlog/tasks/{created.id}/"
    assert login(po).patch(url, {"status": "todo"}, format="json").status_code == 400
    created.refresh_from_db()
    assert created.status == "done"
