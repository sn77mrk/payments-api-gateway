#!/usr/bin/env bash
# Smoke test against a running instance: REST create + replay, SOAP create + status, booking.
# Usage: scripts/smoke_test.sh [base_url]
set -euo pipefail
BASE="${1:-http://127.0.0.1:8000}"
KEY="smoke-$(date +%s%N)"
A=PL61109010140000071219812874; B=DE89370400440532013000
fail() { echo "FAIL: $*" >&2; exit 1; }

curl -fsS "$BASE/health" | grep -q '"ok"' || fail health
echo "health ok"

body="{\"debtor_iban\":\"$A\",\"creditor_iban\":\"$B\",\"amount\":99.90,\"currency\":\"EUR\"}"
code1=$(curl -s -o /tmp/p1.json -w '%{http_code}' -X POST "$BASE/api/v1/payments" -H "Idempotency-Key: $KEY" -H 'Content-Type: application/json' -d "$body")
code2=$(curl -s -o /tmp/p2.json -w '%{http_code}' -X POST "$BASE/api/v1/payments" -H "Idempotency-Key: $KEY" -H 'Content-Type: application/json' -d "$body")
[ "$code1" = 201 ] && [ "$code2" = 200 ] || fail "idempotency codes $code1/$code2"
id=$(python3 -c 'import json;print(json.load(open("/tmp/p1.json"))["id"])')
[ "$id" = "$(python3 -c 'import json;print(json.load(open("/tmp/p2.json"))["id"])')" ] || fail "replay returned another id"
echo "REST create 201 + replay 200 (id=$id)"

curl -fsS -X PATCH "$BASE/api/v1/payments/$id/status" -H 'Content-Type: application/json' -d '{"status":"BOOKED"}' | grep -q BOOKED || fail booking
echo "status PENDING -> BOOKED ok"

NS=http://example.com/payments/v1; SOAP=http://schemas.xmlsoap.org/soap/envelope/
req="<soapenv:Envelope xmlns:soapenv=\"$SOAP\" xmlns:p=\"$NS\"><soapenv:Body><p:GetPaymentStatusRequest><p:PaymentId>$id</p:PaymentId></p:GetPaymentStatusRequest></soapenv:Body></soapenv:Envelope>"
curl -fsS -X POST "$BASE/soap/payments" -H 'Content-Type: text/xml' -d "$req" | grep -q '<p:Status>BOOKED</p:Status>' || fail soap
echo "SOAP GetPaymentStatus returns BOOKED"
echo "SMOKE TEST PASSED"
