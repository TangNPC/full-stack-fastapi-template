from sqlmodel import Session, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.models import DEFAULT_FEATURE_DEFINITIONS, Feature
from app.features.schemas import FeatureNodePublic


def ensure_default_features_sync(session: Session) -> None:
    existing = {
        feature.key: feature
        for feature in session.exec(select(Feature)).all()
    }
    changed = False

    for item in DEFAULT_FEATURE_DEFINITIONS:
        key = str(item["key"])
        feature = existing.get(key)
        if not feature:
            session.add(Feature(**item))
            changed = True
            continue

        for field, value in item.items():
            if getattr(feature, field) != value:
                setattr(feature, field, value)
                changed = True
        session.add(feature)

    if changed:
        session.commit()


async def list_features(session: AsyncSession) -> list[Feature]:
    result = await session.execute(
        select(Feature).order_by(Feature.sort_order.asc(), Feature.key.asc())
    )
    return list(result.scalars().all())


def _build_tree(features: list[Feature]) -> list[FeatureNodePublic]:
    nodes = {
        feature.key: FeatureNodePublic(
            key=feature.key,
            title=feature.title,
            description=feature.description,
            path=feature.path,
            icon=feature.icon,
            parent_key=feature.parent_key,
            permission_key=feature.permission_key,
            nav_location=feature.nav_location,
            sort_order=feature.sort_order,
            visible=feature.visible,
            is_group=feature.is_group,
            show_in_role_editor=feature.show_in_role_editor,
            created_at=feature.created_at,
            updated_at=feature.updated_at,
            children=[],
        )
        for feature in features
    }

    roots: list[FeatureNodePublic] = []
    for feature in features:
        node = nodes[feature.key]
        if feature.parent_key and feature.parent_key in nodes:
            nodes[feature.parent_key].children.append(node)
        else:
            roots.append(node)

    def sort_nodes(items: list[FeatureNodePublic]) -> None:
        items.sort(key=lambda item: (item.sort_order, item.key))
        for item in items:
            sort_nodes(item.children)

    sort_nodes(roots)
    return roots


async def get_feature_tree(session: AsyncSession) -> list[FeatureNodePublic]:
    return _build_tree(await list_features(session))


async def get_assignable_permission_keys(session: AsyncSession) -> set[str]:
    features = await list_features(session)
    return {
        feature.permission_key
        for feature in features
        if feature.show_in_role_editor and feature.permission_key
    }


def get_assignable_permission_keys_sync(session: Session) -> set[str]:
    features = session.exec(
        select(Feature).order_by(Feature.sort_order.asc(), Feature.key.asc())
    ).all()
    return {
        feature.permission_key
        for feature in features
        if feature.show_in_role_editor and feature.permission_key
    }


def build_full_permissions(permission_keys: set[str]) -> dict[str, bool]:
    return {key: True for key in sorted(permission_keys)}


async def get_default_route_for_permissions(
    session: AsyncSession,
    permissions: dict[str, bool],
) -> str:
    features = await list_features(session)
    for feature in features:
        if not feature.visible or feature.is_group or not feature.path:
            continue
        permission_key = feature.permission_key
        if permission_key and permissions.get(permission_key):
            return feature.path
    return "/login"
