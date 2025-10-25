from aiogram import Router, F
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_maker
from app.bot.states import (
    AddClientSG,
    SearchClientSG,
    AddSubscriptionSG,
    DeductNSessionsSG,
)
from app.repositories import clients as clients_repo
from app.repositories import subscriptions as subs_repo
from app.bot.keyboards import (
    clients_list_kb,
    client_actions_kb,
    subscription_actions_kb,
)
from app.utils.phone import normalize_phone


def get_router() -> Router:
    router = Router(name=__name__)

    @router.message(Command("start"))
    async def cmd_start(m: Message):
        text = (
            "Привет! Я бот для управления клиентами и абонементами.\n\n"
            "Команды:\n"
            "/add_client — добавить клиента (имя, телефон)\n"
            "/find_client {запрос} — найти клиента по имени или телефону\n\n"
            "После поиска можно открывать карточку клиента и управлять абонементами."
        )
        await m.answer(text)

    # ------ Add client ------
    @router.message(Command("add_client"))
    async def cmd_add_client(m: Message, state: FSMContext):
        await state.set_state(AddClientSG.waiting_for_name)
        await m.answer("Введите имя клиента:")

    @router.message(AddClientSG.waiting_for_name, F.text)
    async def add_client_name(m: Message, state: FSMContext):
        name = (m.text or "").strip()
        if not name:
            await m.answer("Имя не может быть пустым, введите имя ещё раз:")
            return
        await state.update_data(name=name)
        await state.set_state(AddClientSG.waiting_for_phone)
        await m.answer("Введите телефон клиента:")

    @router.message(AddClientSG.waiting_for_phone, F.text)
    async def add_client_phone(m: Message, state: FSMContext):
        phone_raw = (m.text or "").strip()
        phone = normalize_phone(phone_raw)
        if not phone:
            await m.answer("Телефон некорректный. Введите телефон ещё раз:")
            return

        data = await state.get_data()
        name = data["name"]

        async with async_session_maker() as session:  # type: AsyncSession
            # Проверим дубль по телефону
            existing = await clients_repo.get_client_by_phone(session, phone)
            if existing:
                await m.answer(f"Клиент с таким телефоном уже существует: <b>{existing.name}</b> [{existing.phone}]")
                await state.clear()
                return
            client = await clients_repo.create_client(session, name=name, phone=phone)

        await m.answer(f"Клиент создан: <b>{client.name}</b> [{client.phone}] (ID: {client.id})")
        await state.clear()

    # ------ Search client ------
    @router.message(Command("find_client"))
    async def cmd_find_client(m: Message, command: CommandObject, state: FSMContext):
        query = (command.args or "").strip() if command else ""
        if not query:
            await state.set_state(SearchClientSG.waiting_for_query)
            await m.answer("Введите строку для поиска (имя или телефон):")
            return
        await _perform_search_and_show(m, query)

    @router.message(SearchClientSG.waiting_for_query, F.text)
    async def on_search_query(m: Message, state: FSMContext):
        query = (m.text or "").strip()
        await _perform_search_and_show(m, query)
        await state.clear()

    async def _perform_search_and_show(m: Message, query: str):
        if not query:
            await m.answer("Пустой запрос. Введите имя или телефон.")
            return
        async with async_session_maker() as session:  # type: AsyncSession
            results = await clients_repo.search_clients(session, query)
        if not results:
            await m.answer("Ничего не найдено.")
            return
        items = [(c.id, f"{c.name} [{c.phone}] (ID:{c.id})") for c in results]
        await m.answer("Найденные клиенты:", reply_markup=clients_list_kb(items))

    # ------ Client view ------
    @router.callback_query(F.data.startswith("client:view:"))
    async def cb_view_client(cq: CallbackQuery):
        _, _, cid_str = cq.data.split(":")
        client_id = int(cid_str)
        async with async_session_maker() as session:
            client = await clients_repo.get_client_by_id(session, client_id)
            if not client:
                await cq.answer("Клиент не найден", show_alert=True)
                return
            # Покажем краткую сводку по активным абонементам
            active = [s for s in client.subscriptions if s.is_active]
            active_summary = (
                "\n".join(
                    f"• #{s.id} {s.title or 'Без названия'} — {s.remaining_sessions}/{s.total_sessions}"
                    for s in active
                ) or "Нет активных абонементов"
            )
            text = (
                f"<b>{client.name}</b>\n"
                f"Телефон: <code>{client.phone}</code>\n"
                f"ID: <code>{client.id}</code>\n\n"
                f"<b>Активные абонементы:</b>\n{active_summary}"
            )
        await cq.message.edit_text(text, reply_markup=client_actions_kb(client_id))
        await cq.answer()

    # ------ Add subscription ------
    @router.callback_query(F.data.startswith("sub:add:"))
    async def cb_sub_add(cq: CallbackQuery, state: FSMContext):
        _, _, cid_str = cq.data.split(":")
        await state.update_data(add_sub_client_id=int(cid_str))
        await state.set_state(AddSubscriptionSG.waiting_for_total_sessions)
        await cq.message.answer("Введите количество занятий (целое число > 0):")
        await cq.answer()

    @router.message(AddSubscriptionSG.waiting_for_total_sessions, F.text)
    async def on_sub_total_sessions(m: Message, state: FSMContext):
        text = (m.text or "").strip()
        if not text.isdigit() or int(text) <= 0:
            await m.answer("Нужно положительное целое число. Попробуйте снова:")
            return
        await state.update_data(total_sessions=int(text))
        await state.set_state(AddSubscriptionSG.waiting_for_title_optional)
        await m.answer("Введите название абонемента (или '-' чтобы пропустить):")

    @router.message(AddSubscriptionSG.waiting_for_title_optional, F.text)
    async def on_sub_title(m: Message, state: FSMContext):
        title_raw = (m.text or "").strip()
        title = None if title_raw in ("-", "") else title_raw

        data = await state.get_data()
        client_id: int = data["add_sub_client_id"]
        total_sessions: int = data["total_sessions"]

        async with async_session_maker() as session:
            sub = await subs_repo.create_subscription(session, client_id=client_id, total_sessions=total_sessions, title=title)

        await m.answer(
            f"Абонемент создан: #{sub.id} {sub.title or 'Без названия'} "
            f"{sub.remaining_sessions}/{sub.total_sessions} (клиент ID {client_id})"
        )
        await state.clear()

    # ------ List subscriptions ------
    @router.callback_query(F.data.startswith("sub:list:"))
    async def cb_sub_list(cq: CallbackQuery):
        _, _, cid_str = cq.data.split(":")
        client_id = int(cid_str)
        async with async_session_maker() as session:
            subs = await subs_repo.list_subscriptions(session, client_id)
        if not subs:
            await cq.message.edit_text("Абонементов нет.", reply_markup=client_actions_kb(client_id))
            await cq.answer()
            return
        # Покажем первый, или последовательный показ? Выведем список с кнопками на каждый.
        lines = ["<b>Абонементы клиента:</b>"]
        for s in subs:
            status = "активен" if s.is_active else "неактивен"
            lines.append(
                f"• #{s.id} {s.title or 'Без названия'} — {s.remaining_sessions}/{s.total_sessions} ({status})"
            )
        await cq.message.edit_text("\n".join(lines), reply_markup=_subs_inline_kb(subs))
        await cq.answer()

    def _subs_inline_kb(subs):
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        rows = []
        for s in subs:
            rows.append([
                InlineKeyboardButton(text=f"#{s.id} Открыть", callback_data=f"sub:open:{s.id}")
            ])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.callback_query(F.data.startswith("sub:open:"))
    async def cb_sub_open(cq: CallbackQuery):
        _, _, sub_id_str = cq.data.split(":")
        sub_id = int(sub_id_str)
        async with async_session_maker() as session:
            s = await subs_repo.get_subscription(session, sub_id)
        if not s:
            await cq.answer("Абонемент не найден", show_alert=True)
            return
        status = "Активен" if s.is_active else "Неактивен"
        text = (
            f"<b>Абонемент #{s.id}</b>\n"
            f"Название: {s.title or 'Без названия'}\n"
            f"Осталось/Всего: {s.remaining_sessions}/{s.total_sessions}\n"
            f"Период: {s.start_date or '-'} — {s.end_date or '-'}\n"
            f"Статус: {status}"
        )
        await cq.message.edit_text(text, reply_markup=subscription_actions_kb(s.id))
        await cq.answer()

    # ------ Deduct sessions ------
    @router.callback_query(F.data.startswith("sub:deduct1:"))
    async def cb_sub_deduct1(cq: CallbackQuery):
        _, _, sub_id_str = cq.data.split(":")
        sub_id = int(sub_id_str)
        async with async_session_maker() as session:
            s = await subs_repo.deduct_sessions(session, sub_id, 1)
        if not s:
            await cq.answer("Абонемент не найден", show_alert=True)
            return
        await _refresh_sub_view(cq, s.id)
        await cq.answer("Списано 1.")

    @router.callback_query(F.data.startswith("sub:deductn:"))
    async def cb_sub_deductn(cq: CallbackQuery, state: FSMContext):
        _, _, sub_id_str = cq.data.split(":")
        sub_id = int(sub_id_str)
        await state.set_state(DeductNSessionsSG.waiting_for_number)
        await state.update_data(deduct_sub_id=sub_id)
        await cq.message.answer("Введите число занятий для списания (целое > 0):")
        await cq.answer()

    @router.message(DeductNSessionsSG.waiting_for_number, F.text)
    async def on_deduct_n(m: Message, state: FSMContext):
        text = (m.text or "").strip()
        if not text.isdigit() or int(text) <= 0:
            await m.answer("Нужно положительное целое число. Попробуйте снова:")
            return
        data = await state.get_data()
        sub_id = int(data["deduct_sub_id"])
        count = int(text)
        async with async_session_maker() as session:
            s = await subs_repo.deduct_sessions(session, sub_id, count)
        if not s:
            await m.answer("Абонемент не найден.")
            await state.clear()
            return
        await m.answer(f"Списано {count}. Осталось: {s.remaining_sessions}/{s.total_sessions}.")
        await state.clear()

    # ------ Toggle active ------
    @router.callback_query(F.data.startswith("sub:toggle:"))
    async def cb_sub_toggle(cq: CallbackQuery):
        _, _, sub_id_str = cq.data.split(":")
        sub_id = int(sub_id_str)
        async with async_session_maker() as session:
            s = await subs_repo.toggle_active(session, sub_id)
        if not s:
            await cq.answer("Абонемент не найден", show_alert=True)
            return
        await _refresh_sub_view(cq, s.id)
        await cq.answer("Статус переключен.")

    async def _refresh_sub_view(cq: CallbackQuery, sub_id: int):
        async with async_session_maker() as session:
            s = await subs_repo.get_subscription(session, sub_id)
        if not s:
            await cq.message.edit_text("Абонемент не найден.")
            return
        status = "Активен" if s.is_active else "Неактивен"
        text = (
            f"<b>Абонемент #{s.id}</b>\n"
            f"Название: {s.title or 'Без названия'}\n"
            f"Осталось/Всего: {s.remaining_sessions}/{s.total_sessions}\n"
            f"Период: {s.start_date or '-'} — {s.end_date or '-'}\n"
            f"Статус: {status}"
        )
        await cq.message.edit_text(text, reply_markup=subscription_actions_kb(s.id))

    return router