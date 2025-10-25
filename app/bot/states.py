from aiogram.fsm.state import StatesGroup, State


class AddClientSG(StatesGroup):
    waiting_for_name = State()
    waiting_for_phone = State()


class SearchClientSG(StatesGroup):
    waiting_for_query = State()


class AddSubscriptionSG(StatesGroup):
    waiting_for_total_sessions = State()
    waiting_for_title_optional = State()


class DeductNSessionsSG(StatesGroup):
    waiting_for_number = State()  # context carries sub_id