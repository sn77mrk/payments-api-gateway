"""Use cases on top of the database, independent of the transport (REST or SOAP)."""
from sqlalchemy.orm import Session

from .db import Payment, find_by_key
from .rules import RuleError, check_transition, validate_payment


def create_payment(session: Session, key: str, debtor: str, creditor: str, amount, currency: str) -> tuple[Payment, bool]:
    """Returns (payment, created). A repeated idempotency key returns the stored payment."""
    existing = find_by_key(session, key)
    if existing:
        same = (existing.debtor_iban, existing.creditor_iban, str(existing.amount), existing.currency) == (
            debtor.replace(" ", "").upper(), creditor.replace(" ", "").upper(),
            f"{validate_payment(debtor, creditor, amount, currency):.2f}", currency)
        if not same:
            raise RuleError("IDEMPOTENCY_CONFLICT", "same key used with a different payload")
        return existing, False
    amt = validate_payment(debtor, creditor, amount, currency)
    p = Payment(idempotency_key=key, debtor_iban=debtor.replace(" ", "").upper(),
                creditor_iban=creditor.replace(" ", "").upper(), amount=amt, currency=currency)
    session.add(p)
    session.commit()
    return p, True


def change_status(session: Session, payment: Payment, new: str) -> Payment:
    check_transition(payment.status, new)
    payment.status = new
    session.commit()
    return payment
