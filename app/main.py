"""Payments API gateway: REST (FastAPI) and SOAP interfaces over one service layer."""
import logging
import os
import time
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import soap
from .db import Payment, make_engine, make_session_factory
from .rules import RuleError
from .service import change_status, create_payment

log = logging.getLogger("payments")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format='{"ts":"%(asctime)s","lvl":"%(levelname)s","msg":"%(message)s"}')


class PaymentIn(BaseModel):
    debtor_iban: str
    creditor_iban: str
    amount: float = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)


class PaymentOut(BaseModel):
    id: int
    debtor_iban: str
    creditor_iban: str
    amount: float
    currency: str
    status: str


class StatusIn(BaseModel):
    status: str


def create_app(database_url: str | None = None) -> FastAPI:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    app = FastAPI(title="Payments API gateway", version="1.0.0")

    def get_session():
        with factory() as s:
            yield s

    @app.middleware("http")
    async def request_log(request: Request, call_next):
        rid = request.headers.get("x-request-id", uuid.uuid4().hex[:12])
        t0 = time.perf_counter()
        resp = await call_next(request)
        resp.headers["x-request-id"] = rid
        log.info("%s %s %s %.1fms rid=%s", request.method, request.url.path, resp.status_code, (time.perf_counter() - t0) * 1000, rid)
        return resp

    @app.exception_handler(RuleError)
    async def rule_error_handler(_: Request, exc: RuleError):
        return JSONResponse(status_code=422 if exc.code != "IDEMPOTENCY_CONFLICT" else 409,
                            content={"code": exc.code, "message": exc.message})

    @app.get("/health")
    def health():
        return {"status": "ok", "pid": os.getpid()}

    def out(p: Payment) -> PaymentOut:
        return PaymentOut(id=p.id, debtor_iban=p.debtor_iban, creditor_iban=p.creditor_iban,
                          amount=float(p.amount), currency=p.currency, status=p.status)

    @app.post("/api/v1/payments", response_model=PaymentOut, status_code=201)
    def post_payment(body: PaymentIn, response: Response, idempotency_key: str = Header(min_length=8, max_length=64),
                     session=Depends(get_session)):
        p, created = create_payment(session, idempotency_key, body.debtor_iban, body.creditor_iban, body.amount, body.currency)
        if not created:
            response.status_code = 200
        return out(p)

    @app.get("/api/v1/payments/{payment_id}", response_model=PaymentOut)
    def get_payment(payment_id: int, session=Depends(get_session)):
        p = session.get(Payment, payment_id)
        if not p:
            raise HTTPException(404, "payment not found")
        return out(p)

    @app.get("/api/v1/payments", response_model=list[PaymentOut])
    def list_payments(status: str | None = None, limit: int = 50, session=Depends(get_session)):
        q = select(Payment).order_by(Payment.id.desc()).limit(min(limit, 200))
        if status:
            q = q.where(Payment.status == status)
        return [out(p) for p in session.scalars(q)]

    @app.patch("/api/v1/payments/{payment_id}/status", response_model=PaymentOut)
    def patch_status(payment_id: int, body: StatusIn, session=Depends(get_session)):
        p = session.get(Payment, payment_id)
        if not p:
            raise HTTPException(404, "payment not found")
        return out(change_status(session, p, body.status))

    @app.get("/soap/payments")
    def wsdl(request: Request):
        if "wsdl" not in request.query_params:
            raise HTTPException(400, "use ?wsdl")
        return Response(soap.WSDL, media_type="text/xml")

    @app.post("/soap/payments")
    async def soap_endpoint(request: Request, session=Depends(get_session)):
        try:
            op, f = soap.parse_request(await request.body())
        except Exception as e:  # malformed XML
            return Response(soap.fault("MALFORMED_XML", str(e)), status_code=500, media_type="text/xml")
        try:
            if op == "CreatePaymentRequest":
                p, _ = create_payment(session, f.get("IdempotencyKey", ""), f.get("DebtorIban", ""),
                                      f.get("CreditorIban", ""), f.get("Amount", ""), f.get("Currency", ""))
                return Response(soap.response("CreatePayment", {"PaymentId": p.id, "Status": p.status}), media_type="text/xml")
            if op == "GetPaymentStatusRequest":
                p = session.get(Payment, int(f.get("PaymentId", "0") or 0))
                if not p:
                    return Response(soap.fault("NOT_FOUND", "payment not found"), status_code=500, media_type="text/xml")
                return Response(soap.response("GetPaymentStatus", {"Status": p.status}), media_type="text/xml")
            return Response(soap.fault("UNKNOWN_OPERATION", op), status_code=500, media_type="text/xml")
        except RuleError as e:
            return Response(soap.fault(e.code, e.message), status_code=500, media_type="text/xml")

    return app


app = create_app() if os.getenv("PAYMENTS_AUTOSTART", "1") == "1" else None
