from typing import Sequence
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Client
from app.utils.phone import normalize_phone


async def create_client(session: AsyncSession, name: str, phone: str) -> Client:
    phone_norm = normalize_phone(phone)
    client = Client(name=name.strip(), phone=phone_norm)
    session.add(client)
    await session.commit()
    await session.refresh(client)
    return client


async def get_client_by_id(session: AsyncSession, client_id: int) -> Client | None:
    result = await session.execute(select(Client).where(Client.id == client_id))
    return result.scalar_one_or_none()


async def get_client_by_phone(session: AsyncSession, phone: str) -> Client | None:
    phone_norm = normalize_phone(phone)
    result = await session.execute(select(Client).where(Client.phone == phone_norm))
    return result.scalar_one_or_none()


async def search_clients(session: AsyncSession, query: str, limit: int = 20) -> Sequence[Client]:
    q = query.strip()
    # Поиск по номеру телефона точный (после нормализации), по имени — ILIKE
    phone_norm = normalize_phone(q)
    stmt = (
        select(Client)
        .where(
            (func.lower(Client.name).like(f"%{q.lower()}%"))
            | (Client.phone == phone_norm)
        )
        .order_by(Client.id.desc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    return result.scalars().all()