"""Regras do roadmap (UC-04): planear pedidos em releases, dependências e riscos."""

from django.utils import timezone

from apps.collaboration.notifications import notify_status_change
from apps.requests.models import Status
from apps.requests.services import bump_version
from apps.roadmap.models import PlannedFeature, Release

# Pedidos que podem entrar numa release.
CAN_PLAN = {Status.APPROVED, Status.PLANNED, Status.IN_PROGRESS, Status.RELEASED}


def plan(item, release: Release, actor) -> PlannedFeature:
    """Põe o pedido na release (ou muda-o de release). Um pedido aprovado passa a planeado."""
    feature, _ = PlannedFeature.objects.update_or_create(
        request=item, defaults={"release": release}
    )
    if item.status == Status.APPROVED:
        item.status = Status.PLANNED
        item.save(update_fields=["status", "updated_at"])
        label = f"Status → {Status.PLANNED.label}"
        bump_version(item, actor, f"{label} ({release.name})", public=f"{label} ({release.name})")
        notify_status_change(item, actor)
    else:
        bump_version(item, actor, f"Planned in release {release.name}")
    return feature


def creates_cycle(item, depends_on) -> bool:
    """True se `item` passar a depender de si próprio, direta ou indiretamente."""
    current, seen = depends_on, set()
    while current is not None and current.pk not in seen:
        if current.pk == item.pk:
            return True
        seen.add(current.pk)
        planned = PlannedFeature.objects.filter(request=current).first()
        current = planned.depends_on if planned else None
    return False


def is_blocked(feature: PlannedFeature, release_of: dict[int, Release]) -> bool:
    """Bloqueada: a dependência não está entregue e não fica pronta antes desta release."""
    dependency = feature.depends_on
    if dependency is None or dependency.status == Status.RELEASED:
        return False
    other = release_of.get(dependency.pk)
    return other is None or other.release_date >= feature.release.release_date


def release_data(release: Release, release_of: dict[int, Release]) -> dict:
    features = []
    risks = []
    for feature in release.features.all():
        item = feature.request
        blocked = is_blocked(feature, release_of)
        dependency = feature.depends_on
        if blocked:
            risks.append(f'"{item.title}" is blocked by "{dependency.title}".')
        features.append(
            {
                "id": item.id,
                "key": item.key,
                "title": item.title,
                "status": item.status,
                "status_label": item.get_status_display(),
                "depends_on": {
                    "id": dependency.id,
                    "key": dependency.key,
                    "title": dependency.title,
                }
                if dependency
                else None,
                "blocked": blocked,
            }
        )
    open_features = [f for f in features if f["status"] != Status.RELEASED]
    if release.release_date < timezone.localdate() and open_features:
        risks.append(f"The release date has passed with {len(open_features)} feature(s) open.")
    return {
        "id": release.id,
        "name": release.name,
        "start_date": release.start_date.isoformat(),
        "release_date": release.release_date.isoformat(),
        "milestones": [
            {"id": m.id, "name": m.name, "date": m.date.isoformat()}
            for m in release.milestones.all()
        ],
        "features": features,
        "at_risk": bool(risks),
        "risks": risks,
    }
