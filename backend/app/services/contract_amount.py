"""Valores do contrato em centavos, sem arredondar cada parcela isoladamente."""
from calendar import monthrange
from datetime import date
from decimal import Decimal


def cents(value: float) -> int:
    return int((Decimal(str(value)) * 100).to_integral_exact())


def _group(n: int) -> str:
    units = ("", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove",
             "dez", "onze", "doze", "treze", "quatorze", "quinze", "dezesseis", "dezessete",
             "dezoito", "dezenove")
    tens = ("", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa")
    hundreds = ("", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos",
                "seiscentos", "setecentos", "oitocentos", "novecentos")
    if n == 100:
        return "cem"
    h, rest = divmod(n, 100)
    parts = [hundreds[h]]
    if rest >= 20:
        t, rest = divmod(rest, 10)
        parts.append(tens[t])
    return " e ".join(filter(None, [*parts, units[rest]]))


def amount_words(value: float) -> str:
    reais, coins = divmod(cents(value), 100)
    millions, remainder = divmod(reais, 1_000_000)
    thousands, units = divmod(remainder, 1_000)
    text = ""
    if millions:
        text = "um milhão" if millions == 1 else _group(millions) + " milhões"
    for number, part, final in (
        (thousands, "mil" if thousands == 1 else _group(thousands) + " mil", not units),
        (units, _group(units), True),
    ):
        if number:
            if text:
                text += " e " if final and (number < 100 or number % 100 == 0) else " "
            text += part
    if reais:
        if not remainder:
            text += " de"
        text += " real" if reais == 1 else " reais"
    if coins:
        text += (" e " if reais else "") + _group(coins) + (" centavo" if coins == 1 else " centavos")
    return text or "zero reais"


def schedule(value: float, count: int, first: date):
    """Conserva o dia original após meses curtos e distribui os centavos residuais."""
    base, extra = divmod(cents(value), count)
    for index in range(count):
        year, month = divmod(first.month - 1 + index, 12)
        year += first.year
        month += 1
        due = date(year, month, min(first.day, monthrange(year, month)[1]))
        yield due, (base + (index < extra)) / 100
