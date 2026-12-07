"""Roadmap: releases, milestones, funcionalidades e dependências (UC-04)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.collaboration.models import Notification
from apps.roadmap.models import PlannedFeature, Release


def day(offset: int) -> str:
    return (timezone.localdate() + timedelta(days=offset)).isoformat()


@pytest.fixture
def release(workspace):
    return Release.objects.create(
        workspace=workspace,
        name="v2.3",
        start_date=timezone.localdate(),
        release_date=timezone.localdate() + timedelta(days=30),
    )


@pytest.fixture
def approved(make_request):
    def _make(title, status="approved"):
        item = make_request(title=title)
        item.status = status
        item.save()
        return item

    return _make


def test_pm_creates_a_release(login, pm):
    body = {"name": "v2.4", "start_date": day(1), "release_date": day(60)}
    response = login(pm).post("/api/roadmap/", body, format="json")
    assert response.status_code == 201
    roadmap = login(pm).get("/api/roadmap/").data
    assert [r["name"] for r in roadmap["releases"]] == ["v2.4"]
    assert roadmap["can_edit"] is True


def test_release_date_cannot_be_in_the_past(login, po):
    body = {"name": "old", "start_date": day(-30), "release_date": day(-1)}
    response = login(po).post("/api/roadmap/", body, format="json")
    assert response.status_code == 400
    assert "release_date" in response.data


def test_release_names_are_unique(login, po, release):
    body = {"name": "V2.3", "start_date": day(1), "release_date": day(10)}
    assert login(po).post("/api/roadmap/", body, format="json").status_code == 400


def test_planning_an_approved_request_marks_it_planned(login, po, customer, release, approved):
    item = approved("Schedule an order in advance")
    url = f"/api/roadmap/releases/{release.id}/features/"
    assert login(po).post(url, {"request": item.id}, format="json").status_code == 204
    item.refresh_from_db()
    assert item.status == "planned"
    assert item.versions.first().public_summary == "Status → Planned (v2.3)"
    assert Notification.objects.filter(recipient=customer).exists()
    roadmap = login(po).get("/api/roadmap/").data
    assert roadmap["releases"][0]["features"][0]["key"] == item.key
    assert roadmap["unplanned"] == []


def test_only_approved_requests_can_be_planned(login, po, release, make_request):
    item = make_request()
    url = f"/api/roadmap/releases/{release.id}/features/"
    assert login(po).post(url, {"request": item.id}, format="json").status_code == 400


def test_a_request_is_in_one_release_at_most(login, po, workspace, release, approved):
    item = approved("A")
    later = Release.objects.create(
        workspace=workspace,
        name="v2.4",
        start_date=release.release_date,
        release_date=release.release_date + timedelta(days=30),
    )
    api = login(po)
    api.post(f"/api/roadmap/releases/{release.id}/features/", {"request": item.id}, format="json")
    api.post(f"/api/roadmap/releases/{later.id}/features/", {"request": item.id}, format="json")
    assert PlannedFeature.objects.get(request=item).release == later


def test_dependency_on_unfinished_feature_blocks_the_release(login, pm, release, approved):
    slots = approved("Time slot service", status="in_progress")
    schedule = approved("Schedule an order in advance")
    api = login(pm)
    for item in (slots, schedule):
        api.post(
            f"/api/roadmap/releases/{release.id}/features/", {"request": item.id}, format="json"
        )
    response = api.patch(
        f"/api/roadmap/features/{schedule.id}/", {"depends_on": slots.id}, format="json"
    )
    assert response.status_code == 204
    data = api.get("/api/roadmap/").data["releases"][0]
    blocked = {f["title"]: f["blocked"] for f in data["features"]}
    assert blocked == {"Time slot service": False, "Schedule an order in advance": True}
    assert data["at_risk"] is True
    assert data["risks"] == ['"Schedule an order in advance" is blocked by "Time slot service".']

    # Quando a dependência é entregue, deixa de haver bloqueio.
    slots.status = "released"
    slots.save()
    assert api.get("/api/roadmap/").data["releases"][0]["at_risk"] is False


def test_dependencies_cannot_form_a_cycle(login, po, release, approved):
    a, b = approved("A"), approved("B")
    api = login(po)
    for item in (a, b):
        api.post(
            f"/api/roadmap/releases/{release.id}/features/", {"request": item.id}, format="json"
        )
    api.patch(f"/api/roadmap/features/{a.id}/", {"depends_on": b.id}, format="json")
    response = api.patch(f"/api/roadmap/features/{b.id}/", {"depends_on": a.id}, format="json")
    assert response.status_code == 400
    response = api.patch(f"/api/roadmap/features/{a.id}/", {"depends_on": a.id}, format="json")
    assert response.status_code == 400


def test_milestones_and_removal(login, po, release, approved):
    item = approved("A")
    api = login(po)
    url = f"/api/roadmap/releases/{release.id}/milestones/"
    assert api.post(url, {"name": "Beta", "date": day(10)}, format="json").status_code == 201
    api.post(f"/api/roadmap/releases/{release.id}/features/", {"request": item.id}, format="json")
    assert api.delete(f"/api/roadmap/features/{item.id}/").status_code == 204
    data = api.get("/api/roadmap/").data
    assert data["releases"][0]["milestones"][0]["name"] == "Beta"
    assert data["releases"][0]["features"] == []


def test_permissions(login, customer, developer, outsider, release):
    assert login(customer).get("/api/roadmap/").status_code == 403
    assert login(developer).get("/api/roadmap/").data["can_edit"] is False
    body = {"name": "x", "start_date": day(1), "release_date": day(2)}
    assert login(developer).post("/api/roadmap/", body, format="json").status_code == 403
    url = f"/api/roadmap/releases/{release.id}/milestones/"
    assert (
        login(outsider).post(url, {"name": "x", "date": day(1)}, format="json").status_code == 404
    )
