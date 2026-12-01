from lxml import etree
from app.soap import NS, SOAP
from tests.conftest import GOOD_A, GOOD_B


def env(inner):
    return f'<soapenv:Envelope xmlns:soapenv="{SOAP}" xmlns:p="{NS}"><soapenv:Body>{inner}</soapenv:Body></soapenv:Envelope>'.encode()


def create_xml(key="soap-key-0001", amount="10.00", cur="PLN"):
    return env(f"<p:CreatePaymentRequest><p:IdempotencyKey>{key}</p:IdempotencyKey><p:DebtorIban>{GOOD_A}</p:DebtorIban>"
               f"<p:CreditorIban>{GOOD_B}</p:CreditorIban><p:Amount>{amount}</p:Amount><p:Currency>{cur}</p:Currency></p:CreatePaymentRequest>")


def text(resp, tag):
    return etree.fromstring(resp.content).find(f".//{{{NS}}}{tag}").text


def test_wsdl(client):
    r = client.get("/soap/payments?wsdl")
    assert r.status_code == 200 and b"PaymentsService" in r.content
    etree.fromstring(r.content)  # well-formed


def test_create_then_status_over_soap(client):
    r = client.post("/soap/payments", content=create_xml())
    assert r.status_code == 200 and text(r, "Status") == "PENDING"
    pid = text(r, "PaymentId")
    q = client.post("/soap/payments", content=env(f"<p:GetPaymentStatusRequest><p:PaymentId>{pid}</p:PaymentId></p:GetPaymentStatusRequest>"))
    assert text(q, "Status") == "PENDING"


def test_soap_and_rest_share_the_same_data(client):
    pid = int(text(client.post("/soap/payments", content=create_xml()), "PaymentId"))
    assert client.get(f"/api/v1/payments/{pid}").json()["currency"] == "PLN"


def test_fault_for_business_error(client):
    r = client.post("/soap/payments", content=create_xml(cur="JPY"))
    assert r.status_code == 500 and b"UNSUPPORTED_CURRENCY" in r.content


def test_fault_for_malformed_and_unknown(client):
    assert b"MALFORMED_XML" in client.post("/soap/payments", content=b"<not xml").content
    assert b"UNKNOWN_OPERATION" in client.post("/soap/payments", content=env("<p:Nope/>")).content
    assert b"NOT_FOUND" in client.post("/soap/payments", content=env("<p:GetPaymentStatusRequest><p:PaymentId>77</p:PaymentId></p:GetPaymentStatusRequest>")).content


def test_xxe_is_not_resolved(client):
    evil = (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>'
            + env("<p:GetPaymentStatusRequest><p:PaymentId>&e;</p:PaymentId></p:GetPaymentStatusRequest>").split(b"?>", 1)[-1])
    r = client.post("/soap/payments", content=evil)
    assert b"root:" not in r.content
