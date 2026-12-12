"""User Stories e rastreabilidade (UC-07, UC-11)."""

import pytest

from apps.backlog.models import BacklogItem, Task
from apps.collaboration.models import Comment
from apps.core.auth_views import display_name
from apps.requests.models import RequestVersion
from apps.requirements.models import UserStory


@pytest.fixture
def approved(make_request):
    item = make_request()
    item.status = "approved"
    item.save()
    return item


@pytest.fixture
def fake_ai(settings, monkeypatch):
    """Liga a IA com uma resposta fixa e guarda os prompts enviados."""
    from apps.core import ai

    settings.ANTHROPIC_API_KEY = "test-key"
    calls = []

    def ask_json(system, prompt, schema):
        calls.append(prompt)
        return {
            "story": "As a customer, I want to schedule an order, so that it arrives on time.",
            "criteria": ["An order can be scheduled up to 7 days ahead", "  "],
        }

    monkeypatch.setattr(ai, "ask_json", ask_json)
    return calls


def url(item, end=""):
    return f"/api/requests/{item.id}/story/{end}"


def test_generate_uses_the_ai_and_saves_nothing(login, po, customer, approved, fake_ai):
    Comment.objects.create(request=approved, author=customer, body="Weekly groceries")
    response = login(po).post(url(approved, "generate/"), {}, format="json")
    assert response.status_code == 200
    assert response.data["available"] is True
    assert response.data["generated_by_ai"] is True
    assert response.data["criteria"] == ["An order can be scheduled up to 7 days ahead"]
    assert "Weekly groceries" in fake_ai[0]
    assert not UserStory.objects.exists()


def test_generate_without_ai_returns_an_empty_form(login, po, approved):
    response = login(po).post(url(approved, "generate/"), {}, format="json")
    assert response.status_code == 200
    assert response.data["available"] is False
    assert response.data["text"].startswith("As a customer, I want to schedule an order")
    assert response.data["criteria"] == []


def test_only_the_po_generates_and_only_after_approval(login, po, developer, make_request):
    item = make_request()
    assert login(po).post(url(item, "generate/"), {}, format="json").status_code == 400
    item.status = "approved"
    item.save()
    assert login(developer).post(url(item, "generate/"), {}, format="json").status_code == 403


def test_po_saves_a_draft_and_then_approves(login, po, approved):
    api = login(po)
    body = {"text": "As a customer, I want X, so that Y.", "criteria": [], "approve": False}
    response = api.put(url(approved), body, format="json")
    assert response.status_code == 200
    assert response.data["status"] == "draft"
    assert response.data["key"] == "US-001"

    body.update(criteria=["A", "B", "C"], approve=True, generated_by_ai=True)
    response = api.put(url(approved), body, format="json")
    assert response.data["status"] == "approved"
    assert response.data["criteria"] == ["A", "B", "C"]
    assert response.data["approved_by"] == "Rui Almeida"
    assert response.data["generated_by_ai"] is True
    summaries = list(
        RequestVersion.objects.filter(request=approved).values_list("summary", flat=True)
    )
    assert "User story US-001 approved (3 criteria)" in summaries


def test_cannot_approve_without_criteria(login, po, approved):
    body = {"text": "As a customer, I want X, so that Y.", "criteria": ["  "], "approve": True}
    response = login(po).put(url(approved), body, format="json")
    assert response.status_code == 400
    assert "criteria" in response.data


def test_story_text_is_required(login, po, approved):
    response = login(po).put(url(approved), {"text": " ", "criteria": ["A"]}, format="json")
    assert response.status_code == 400
    assert "text" in response.data


def test_customers_cannot_see_stories(login, customer, approved):
    assert login(customer).get(url(approved)).status_code == 403
    assert login(customer).get("/api/traceability/").status_code == 403


def test_other_workspace_gets_404(login, outsider, approved):
    assert login(outsider).get(url(approved)).status_code == 404


def test_developer_reads_story_but_cannot_edit(login, po, developer, approved):
    login(po).put(
        url(approved), {"text": "As a…", "criteria": ["A"], "approve": True}, format="json"
    )
    api = login(developer)
    response = api.get(url(approved))
    assert response.status_code == 200
    assert response.data["story"]["criteria"] == ["A"]
    assert response.data["can_edit"] is False
    assert api.put(url(approved), {"text": "x"}, format="json").status_code == 403


def test_traceability_shows_chain_and_customer_context(
    login, po, developer, customer, approved, make_request
):
    Comment.objects.create(request=approved, author=po, body="Team note")
    Comment.objects.create(request=approved, author=customer, body="I'd use this weekly")
    login(po).put(
        url(approved), {"text": "As a…", "criteria": ["A"], "approve": True}, format="json"
    )
    make_request(title="Without story")
    response = login(developer).get("/api/traceability/")
    assert response.status_code == 200
    assert len(response.data) == 1
    row = response.data[0]
    assert row["request"]["key"] == approved.key
    assert row["story"]["key"] == "US-001"
    assert row["latest_customer_comment"]["body"] == "I'd use this weekly"
    assert row["tasks"] == []
    # Com uma tarefa no backlog, a cadeia fica completa: pedido → story → tarefa.
    item = BacklogItem.objects.create(request=approved)
    Task.objects.create(item=item, title="Slot picker", assignee=developer, status="in_progress")
    row = login(developer).get("/api/traceability/").data[0]
    assert [(t["title"], t["status"]) for t in row["tasks"]] == [("Slot picker", "in_progress")]
    assert row["tasks"][0]["assignee"] == display_name(developer)


def test_story_list_shows_approved_requests(login, po, approved, make_request):
    make_request(title="Still submitted")
    login(po).put(url(approved), {"text": "As a…", "criteria": ["A"]}, format="json")
    response = login(po).get("/api/stories/")
    assert response.status_code == 200
    assert [r["request"]["key"] for r in response.data] == [approved.key]
    assert response.data[0]["story"]["status"] == "draft"
