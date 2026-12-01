"""Business rules shared by the REST and SOAP interfaces."""
import re
from decimal import Decimal, InvalidOperation

CURRENCIES = {"PLN", "EUR", "USD", "GBP"}
MAX_AMOUNT = Decimal("50000.00")
STATUSES = {"PENDING", "BOOKED", "REJECTED"}
TRANSITIONS = {"PENDING": {"BOOKED", "REJECTED"}, "BOOKED": set(), "REJECTED": set()}


class RuleError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def iban_ok(iban: str) -> bool:
    """ISO 13616 check: country code, length 15-34, mod-97 equals 1."""
    s = iban.replace(" ", "").upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", s):
        return False
    rearranged = s[4:] + s[:4]
    digits = "".join(str(int(c, 36)) for c in rearranged)
    return int(digits) % 97 == 1


def validate_payment(debtor: str, creditor: str, amount, currency: str) -> Decimal:
    if not iban_ok(debtor):
        raise RuleError("INVALID_DEBTOR_IBAN", "debtor IBAN failed the mod-97 check")
    if not iban_ok(creditor):
        raise RuleError("INVALID_CREDITOR_IBAN", "creditor IBAN failed the mod-97 check")
    if debtor.replace(" ", "").upper() == creditor.replace(" ", "").upper():
        raise RuleError("SAME_ACCOUNT", "debtor and creditor must differ")
    if currency not in CURRENCIES:
        raise RuleError("UNSUPPORTED_CURRENCY", f"currency must be one of {sorted(CURRENCIES)}")
    try:
        amt = Decimal(str(amount)).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise RuleError("INVALID_AMOUNT", "amount is not a number") from None
    if amt <= 0 or amt > MAX_AMOUNT:
        raise RuleError("AMOUNT_OUT_OF_RANGE", f"amount must be in (0, {MAX_AMOUNT}]")
    return amt


def check_transition(old: str, new: str) -> None:
    if new not in STATUSES:
        raise RuleError("UNKNOWN_STATUS", f"status must be one of {sorted(STATUSES)}")
    if new not in TRANSITIONS[old]:
        raise RuleError("BAD_TRANSITION", f"{old} -> {new} is not allowed")
