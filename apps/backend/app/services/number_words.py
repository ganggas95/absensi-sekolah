"""Indonesian number spelling for report-card scores and averages."""

from decimal import Decimal, InvalidOperation

_SATUAN = (
    "",
    "Satu",
    "Dua",
    "Tiga",
    "Empat",
    "Lima",
    "Enam",
    "Tujuh",
    "Delapan",
    "Sembilan",
)
_BELASAN = (
    "Sepuluh",
    "Sebelas",
    "Dua Belas",
    "Tiga Belas",
    "Empat Belas",
    "Lima Belas",
    "Enam Belas",
    "Tujuh Belas",
    "Delapan Belas",
    "Sembilan Belas",
)
_PULUHAN = (
    "",
    "",
    "Dua Puluh",
    "Tiga Puluh",
    "Empat Puluh",
    "Lima Puluh",
    "Enam Puluh",
    "Tujuh Puluh",
    "Delapan Puluh",
    "Sembilan Puluh",
)


def _under_100(value: int) -> str:
    if value < 10:
        return _SATUAN[value]
    if value < 20:
        return _BELASAN[value - 10]
    tens, ones = divmod(value, 10)
    return _PULUHAN[tens] + (f" {_SATUAN[ones]}" if ones else "")


def _under_1000(value: int) -> str:
    if value < 100:
        return _under_100(value)
    hundreds, remainder = divmod(value, 100)
    prefix = "Seratus" if hundreds == 1 else f"{_SATUAN[hundreds]} Ratus"
    return prefix + (f" {_under_100(remainder)}" if remainder else "")


def integer_to_words_id(value: int) -> str:
    """Spell an integer from 0 through 999,999,999 in Indonesian."""

    if value < 0:
        raise ValueError("Angka negatif tidak didukung")
    if value == 0:
        return "Nol"
    if value < 1000:
        return _under_1000(value)
    if value < 1_000_000:
        thousands, remainder = divmod(value, 1000)
        prefix = "Seribu" if thousands == 1 else f"{_under_1000(thousands)} Ribu"
        return prefix + (f" {_under_1000(remainder)}" if remainder else "")
    millions, remainder = divmod(value, 1_000_000)
    prefix = "Satu Juta" if millions == 1 else f"{_under_1000(millions)} Juta"
    return prefix + (f" {_under_1000(remainder)}" if remainder else "")


def decimal_to_words_id(value: float | Decimal) -> str:
    """Spell a number; decimal digits are spelled one by one after 'Koma'."""

    try:
        decimal = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("Nilai bukan angka yang valid")
    if decimal == decimal.to_integral_value():
        return integer_to_words_id(int(decimal))
    text = f"{decimal:.2f}"
    integer_part, fractional_part = text.split(".")
    words = integer_to_words_id(int(integer_part))
    decimal_words = " ".join(_SATUAN[int(digit)] for digit in fractional_part)
    return f"{words} Koma {decimal_words}"


def format_number_id(value: float | Decimal | None) -> str:
    if value is None:
        return "-"
    decimal = Decimal(str(value))
    if decimal == decimal.to_integral_value():
        return str(int(decimal))
    return f"{decimal:.2f}".replace(".", ",")


def score_to_words(value: float | Decimal | None) -> str:
    if value is None:
        return "-"
    return decimal_to_words_id(value)
