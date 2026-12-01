from tests.conftest import GOOD_A, GOOD_B

BODY = {"debtor_iban": GOOD_A, "creditor_iban": GOOD_B, "amount": 125.5, "currency": "EUR"}


def post(client, key="key-00000001", body=BODY):
    return client.post("/api/v1/payments", json=body, headers={"Idempotency-Key": key})


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and "x-request-id" in r.headers


def test_create_and_get(client):
    r = post(client)
    assert r.status_code == 201 and r.json()["status"] == "PENDING"
    pid = r.json()["id"]
    assert client.get(f"/api/v1/payments/{pid}").json()["amount"] == 125.5


def test_idempotent_replay_returns_200_same_id(client):
    first = post(client).json()
    r = post(client)
    assert r.status_code == 200 and r.json()["id"] == first["id"]
    assert len(client.get("/api/v1/payments").json()) == 1


def test_idempotency_conflict(client):
    post(client)
    r = post(client, body={**BODY, "amount": 1})
    assert r.status_code == 409 and r.json()["code"] == "IDEMPOTENCY_CONFLICT"


def test_validation_errors(client):
    assert post(client, key="key-00000002", body={**BODY, "currency": "JPY"}).json()["code"] == "UNSUPPORTED_CURRENCY"
    assert client.post("/api/v1/payments", json=BODY).status_code == 422  # missing header
    assert post(client, key="key-00000003", body={**BODY, "amount": -1}).status_code == 422


def test_status_flow_and_filter(client):
    pid = post(client).json()["id"]
    assert client.patch(f"/api/v1/payments/{pid}/status", json={"status": "BOOKED"}).json()["status"] == "BOOKED"
    bad = client.patch(f"/api/v1/payments/{pid}/status", json={"status": "REJECTED"})
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_TRANSITION"
    assert len(client.get("/api/v1/payments", params={"status": "BOOKED"}).json()) == 1
    assert client.get("/api/v1/payments", params={"status": "PENDING"}).json() == []


def test_404(client):
    assert client.get("/api/v1/payments/999").status_code == 404
    assert client.patch("/api/v1/payments/999/status", json={"status": "BOOKED"}).status_code == 404
