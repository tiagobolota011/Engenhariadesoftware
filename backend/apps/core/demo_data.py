"""Pedidos de demonstração para o seed_demo (história dos cenários dos wireframes).

As datas são recuadas para o histórico, o roadmap e o dashboard terem dados.
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone

from apps.backlog.models import BacklogItem, Sprint, Task, Team
from apps.collaboration.models import Comment, Membership, Role
from apps.prioritization.models import Assessment, Vote
from apps.requests.models import Category, RequestVersion, Status
from apps.requests.services import bump_version, create_request
from apps.requirements.models import AcceptanceCriterion, UserStory
from apps.roadmap.models import Milestone, PlannedFeature, Release

# Clientes que só servem para votar; não têm password, não entram na aplicação.
VOTERS = [
    ("ana", "Ana", "Silva"),
    ("bruno", "Bruno", "Lopes"),
    ("carla", "Carla", "Mendes"),
    ("diogo", "Diogo", "Ferreira"),
    ("eva", "Eva", "Martins"),
    ("filipe", "Filipe", "Sousa"),
    ("ines", "Inês", "Rocha"),
    ("joana", "Joana", "Pires"),
]

# history: (há quantos dias, estado). O primeiro é a submissão.
REQUESTS = [
    {
        "title": "Delivery time slots",
        "category": "Ordering",
        "tags": ["delivery"],
        "author": "pedro",
        "description": "Let me choose a two-hour delivery window when I place an order.",
        "importance": "I work during the day and miss deliveries.",
        "history": [
            (60, "submitted"),
            (55, "under_review"),
            (50, "approved"),
            (45, "planned"),
            (20, "in_progress"),
        ],
        "voters": ["pedro", "ana", "bruno", "carla", "diogo", "eva", "joana"],
        "estimate": (4, 8),
        "story": (
            "As a customer, I want to choose a delivery time slot, so that I am at home "
            "when the order arrives.",
            [
                "Slots are two hours long",
                "Full slots cannot be chosen",
                "The chosen slot appears in the order confirmation",
            ],
        ),
    },
    {
        "title": "Export order history to PDF",
        "category": "Account",
        "tags": ["export"],
        "author": "ana",
        "description": "Download my past orders as a PDF for my company's expenses.",
        "importance": "My accountant asks for it every month.",
        "history": [
            (70, "submitted"),
            (66, "under_review"),
            (62, "approved"),
            (58, "planned"),
            (40, "in_progress"),
            (15, "released"),
        ],
        "voters": ["ana", "bruno", "filipe", "ines", "pedro"],
        "estimate": (3, 3),
        "story": (
            "As a customer, I want to export my order history to PDF, so that I can send "
            "it to my accountant.",
            [
                "The PDF lists date, items and total of each order",
                "The customer can choose the month to export",
            ],
        ),
    },
    {
        "title": "Two-factor login",
        "category": "Account",
        "tags": ["security"],
        "author": "bruno",
        "description": "Ask for a code sent by SMS or an authenticator app when I sign in.",
        "importance": "",
        "history": [(40, "submitted"), (35, "under_review"), (30, "approved"), (25, "planned")],
        "voters": ["bruno", "carla", "diogo", "eva", "joana", "pedro"],
        "estimate": (4, 5),
        "story": (
            "As a customer, I want to protect my account with a second login step, so that "
            "nobody else can order with my card.",
            [
                "The customer can turn two-factor login on and off",
                "A wrong code three times blocks login for 15 minutes",
                "Codes expire after 5 minutes",
            ],
        ),
    },
    {
        "title": "Pay with MB WAY",
        "category": "Payments",
        "tags": ["payments", "mobile"],
        "author": "carla",
        "description": "Pay orders with MB WAY using my phone number.",
        "importance": "I don't like typing my card details on the phone.",
        "history": [(30, "submitted"), (26, "under_review"), (20, "approved")],
        "voters": ["carla", "ana", "bruno", "diogo", "eva", "filipe", "ines", "pedro"],
        "estimate": (5, 5),
    },
    {
        "title": "Schedule an order in advance",
        "category": "Ordering",
        "tags": ["scheduling", "mobile"],
        "author": "pedro",
        "description": "Place an order today and choose the day and time it should be delivered, "
        "up to a week ahead.",
        "importance": "I order the same groceries every week and want them on Saturday morning.",
        "history": [(25, "submitted"), (20, "under_review")],
        # A Mariana não vota aqui: vota durante a demo.
        "voters": ["pedro", "ana", "carla", "diogo", "eva", "filipe", "joana"],
        "estimate": (4, 8),
        "comments": [
            ("pedro", 19, "Saturday morning slots would be perfect for families.", False),
            ("catarina", 12, "This depends on the delivery time slots feature.", False),
        ],
    },
    {
        "title": "Recurring weekly orders",
        "category": "Ordering",
        "tags": ["scheduling"],
        "author": "diogo",
        "description": "Repeat the same order automatically every week.",
        "importance": "",
        "history": [(22, "submitted"), (18, "under_review")],
        "voters": ["diogo", "joana", "ines", "mariana"],
        "estimate": (3, 13),
    },
    {
        "title": "Edit order after checkout",
        "category": "Ordering",
        "tags": ["checkout"],
        "author": "eva",
        "description": "Add or remove items until the order is prepared.",
        "importance": "I always forget something.",
        "history": [(15, "submitted"), (10, "under_review")],
        "voters": ["eva", "ana", "bruno", "carla", "filipe", "pedro"],
        # Sem estimativa: aparece como "Missing estimate" na priorização (WF-05).
        "estimate": None,
    },
    {
        "title": "Dark mode",
        "category": "Interface",
        "tags": ["accessibility"],
        "author": "mariana",
        "description": "A dark theme for the app and the website.",
        "importance": "The white screen hurts my eyes at night.",
        "history": [(10, "submitted")],
        "voters": ["mariana", "joana", "ines"],
    },
    {
        "title": "Save favourite products",
        "category": "Catalog",
        "tags": ["favourites"],
        "author": "filipe",
        "description": "Mark products as favourites to find them faster.",
        "importance": "",
        "history": [(5, "submitted")],
        "voters": ["filipe", "bruno"],
    },
    {
        "title": "Search products by barcode",
        "category": "Catalog",
        "tags": ["search", "mobile"],
        "author": "ines",
        "description": "Scan a product's barcode with the camera to find it in the shop.",
        "importance": "",
        "history": [(50, "submitted"), (45, "under_review"), (40, "rejected")],
        "voters": ["ines"],
        "comments": [
            ("rui", 40, "The camera scanner is out of scope this year.", True),
        ],
    },
]


# Releases do roadmap: (nome, início e entrega em dias a partir de hoje, milestones, pedidos).
# "Pay with MB WAY" fica de fora para o PM o planear durante a demo.
RELEASES = [
    ("v2.2", -75, -10, [("Code freeze", -20)], ["Export order history to PDF"]),
    ("v2.3", -30, 25, [("Beta testing", 10)], ["Delivery time slots", "Two-factor login"]),
    ("v2.4", 25, 90, [], []),
]

# Backlog (SCRUM-91): sprint em curso da Team Alpha e tarefas (título, estado, responsável).
# "Two-factor login" fica com tarefas por iniciar: a Catarina inicia uma na demo e o
# pedido passa a In progress.
SPRINTS = [("Sprint 11", -24, -11), ("Sprint 12", -10, 4)]
TASKS = {
    "Export order history to PDF": (
        "Sprint 11",
        [("PDF layout", "done", "catarina"), ("Month filter", "done", "catarina")],
    ),
    "Delivery time slots": (
        "Sprint 12",
        [
            ("Slot picker in checkout", "in_progress", "catarina"),
            ("Slot capacity rules", "todo", None),
        ],
    ),
    "Two-factor login": (
        "Sprint 12",
        [("SMS code sending", "todo", "catarina"), ("Login code screen", "todo", "catarina")],
    ),
}


def _backlog(workspace, users) -> None:
    team = Team.objects.create(workspace=workspace, name="Team Alpha")
    team.members.add(users["catarina"])
    today = timezone.localdate()
    sprints = {
        name: Sprint.objects.create(
            workspace=workspace,
            name=name,
            start_date=today + timedelta(days=start),
            end_date=today + timedelta(days=end),
        )
        for name, start, end in SPRINTS
    }
    for position, (title, (sprint, tasks)) in enumerate(TASKS.items()):
        item = BacklogItem.objects.create(
            request=workspace.requests.get(title=title),
            sprint=sprints[sprint],
            team=team,
            position=position,
        )
        for task_title, status, assignee in tasks:
            Task.objects.create(
                item=item,
                title=task_title,
                status=status,
                assignee=users.get(assignee),
                # O revisor é sempre outra pessoa: aqui o PO.
                reviewer=users["rui"],
            )


def _ago(days: int):
    return timezone.now() - timedelta(days=days)


def _voters(workspace) -> None:
    for username, first, last in VOTERS:
        user, created = User.objects.get_or_create(
            username=username, defaults={"first_name": first, "last_name": last}
        )
        if created:
            user.set_unusable_password()
            user.save()
        Membership.objects.get_or_create(
            user=user, defaults={"workspace": workspace, "role": Role.CUSTOMER}
        )


def create_demo_requests(workspace) -> int:
    """Cria os pedidos de demonstração se o workspace ainda não tiver nenhum."""
    if workspace.requests.exists():
        return 0
    _voters(workspace)
    users = {u.username: u for u in User.objects.filter(membership__workspace=workspace)}
    rui = users["rui"]
    for spec in REQUESTS:
        first_day = spec["history"][0][0]
        item = create_request(
            author=users[spec["author"]],
            title=spec["title"],
            description=spec["description"],
            category=Category.objects.get(workspace=workspace, name=spec["category"]),
            tags=spec["tags"],
            importance=spec["importance"],
        )
        RequestVersion.objects.filter(request=item).update(created_at=_ago(first_day))
        # Cada mudança de estado fica no histórico com a sua data, como faria o PO.
        for days, status in spec["history"][1:]:
            item.status = status
            item.save(update_fields=["status"])
            label = Status(status).label
            bump_version(item, rui, f"Status → {label}", public=f"Status → {label}")
            RequestVersion.objects.filter(request=item, number=item.version).update(
                created_at=_ago(days)
            )
        if spec.get("estimate"):
            impact, effort = spec["estimate"]
            Assessment.objects.create(request=item, impact=impact, effort=effort, updated_by=rui)
        for username in spec["voters"]:
            Vote.objects.create(request=item, user=users[username])
        for username, days, body, decision in spec.get("comments", []):
            comment = Comment.objects.create(
                request=item, author=users[username], body=body, is_decision=decision
            )
            Comment.objects.filter(pk=comment.pk).update(created_at=_ago(days))
        if spec.get("story"):
            text, criteria = spec["story"]
            approved_on = _ago(spec["history"][2][0] - 1)
            story = UserStory.objects.create(
                request=item,
                text=text,
                status=UserStory.Status.APPROVED,
                approved_by=rui,
                approved_at=approved_on,
            )
            AcceptanceCriterion.objects.bulk_create(
                AcceptanceCriterion(story=story, text=c, position=i) for i, c in enumerate(criteria)
            )
        type(item).objects.filter(pk=item.pk).update(
            created_at=_ago(first_day), updated_at=_ago(spec["history"][-1][0])
        )
    for name, start, end, milestones, titles in RELEASES:
        today = timezone.localdate()
        release = Release.objects.create(
            workspace=workspace,
            name=name,
            start_date=today + timedelta(days=start),
            release_date=today + timedelta(days=end),
        )
        for label, offset in milestones:
            Milestone.objects.create(
                release=release, name=label, date=today + timedelta(days=offset)
            )
        for title in titles:
            PlannedFeature.objects.create(
                release=release, request=workspace.requests.get(title=title)
            )
    _backlog(workspace, users)
    return len(REQUESTS)
