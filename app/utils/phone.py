import re


def normalize_phone(phone_raw: str) -> str:
    """
    Приводим номер к каноническому виду:
    - оставляем только цифры и возможный ведущий '+'
    - удаляем пробелы, тире, скобки
    - если есть '+', оставляем его в начале
    """
    phone_raw = phone_raw.strip()
    if not phone_raw:
        return ""

    # Есть ли ведущий +
    has_plus = phone_raw.startswith("+")
    digits = re.sub(r"\D", "", phone_raw)

    if not digits:
        return ""

    return f"+{digits}" if has_plus else digits