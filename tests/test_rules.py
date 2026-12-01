import pytest
from app.rules import RuleError, check_transition, iban_ok, validate_payment
from tests.conftest import GOOD_A, GOOD_B


def test_iban_valid():
    assert iban_ok(GOOD_A) and iban_ok(GOOD_B) and iban_ok("pl61 1090 1014 0000 0712 1981 2874")


@pytest.mark.parametrize("bad", ["", "PL00", "PL61109010140000071219812875", "12345678901234567890", "PL6110901014000007121981287!"])
def test_iban_invalid(bad):
    assert not iban_ok(bad)


def test_validate_ok_and_rounds():
    assert str(validate_payment(GOOD_A, GOOD_B, 10.456, "EUR")) == "10.46"


@pytest.mark.parametrize("args,code", [
    ((GOOD_A, GOOD_A, 1, "PLN"), "SAME_ACCOUNT"),
    ((GOOD_A, GOOD_B, 1, "JPY"), "UNSUPPORTED_CURRENCY"),
    ((GOOD_A, GOOD_B, 0, "PLN"), "AMOUNT_OUT_OF_RANGE"),
    ((GOOD_A, GOOD_B, 50000.01, "PLN"), "AMOUNT_OUT_OF_RANGE"),
    (("bad", GOOD_B, 1, "PLN"), "INVALID_DEBTOR_IBAN"),
    ((GOOD_A, "bad", 1, "PLN"), "INVALID_CREDITOR_IBAN"),
])
def test_validate_rejects(args, code):
    with pytest.raises(RuleError) as e:
        validate_payment(*args)
    assert e.value.code == code


def test_transitions():
    check_transition("PENDING", "BOOKED")
    for old, new in [("BOOKED", "REJECTED"), ("REJECTED", "BOOKED"), ("PENDING", "WEIRD")]:
        with pytest.raises(RuleError):
            check_transition(old, new)
