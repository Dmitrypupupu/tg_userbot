from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def clients_list_kb(clients: list[tuple[int, str]]):
    # clients: list of (id, label)
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"client:view:{cid}")]
        for cid, label in clients
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def client_actions_kb(client_id: int):
    rows = [
        [
            InlineKeyboardButton(text="Добавить абонемент", callback_data=f"sub:add:{client_id}"),
            InlineKeyboardButton(text="Список абонементов", callback_data=f"sub:list:{client_id}"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def subscription_actions_kb(sub_id: int):
    rows = [
        [
            InlineKeyboardButton(text="Списать 1", callback_data=f"sub:deduct1:{sub_id}"),
            InlineKeyboardButton(text="Списать N", callback_data=f"sub:deductn:{sub_id}"),
        ],
        [
            InlineKeyboardButton(text="Активен/Неактивен", callback_data=f"sub:toggle:{sub_id}"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)