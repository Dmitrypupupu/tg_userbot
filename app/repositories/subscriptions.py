from datetime import date
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Subscription


async def create_subscription(
    session: AsyncSession,
    client_id: int,
    total_sessions: int,
    title: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> Subscription:
    sub = Subscription(
        client_id=client_id,
        title=title,
        total_sessions=total_sessions,
        remaining_sessions=total_sessions,
        start_date=start,
        end_date=end,
        is_active=True,
    )
    session.add(sub)
    await session.commit()
    await session.refresh(sub)
    return sub


async def get_subscription(session: AsyncSession, sub_id: int) -> Subscription | None:
    res = await session.execute(select(Subscription).where(Subscription.id == sub_id))
    return res.scalar_one_or_none()


async def list_subscriptions(session: AsyncSession, client_id: int) -> list[Subscription]:
    res = await session.execute(
        select(Subscription)
        .where(Subscription.client_id == client_id)
        .order_by(Subscription.is_active.desc(), Subscription.id.desc())
    )
    return list(res.scalars().all())


async def deduct_sessions(session: AsyncSession, sub_id: int, count: int) -> Subscription | None:
    sub = await get_subscription(session, sub_id)
    if not sub:
        return None
    if count <= 0:
        return sub
    if sub.remaining_sessions <= 0:
        return sub
    new_value = max(0, sub.remaining_sessions - count)
    sub.remaining_sessions = new_value
    await session.commit()
    await session.refresh(sub)
    return sub


async def toggle_active(session: AsyncSession, sub_id: int) -> Subscription | None:
    sub = await get_subscription(session, sub_id)
    if not sub:
        return None
    sub.is_active = not sub.is_active
    await session.commit()
    await session.refresh(sub)
    return sub