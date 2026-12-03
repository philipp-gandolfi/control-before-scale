"""C4 quote API. FastAPI and Pydantic v2; the contract is published as OpenAPI 3.1."""

from contextlib import asynccontextmanager
from datetime import date
import secrets
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from c2.records import QuoteConflict, QuoteNotFound
from model.pricing import QuoteRequest

from .identity import AccessDenied, RateLimited, Session
from .service import PACKAGE, QuotePortal


WEB_DIST = PACKAGE.parent / "web" / "dist"
CODE_PATTERN = r"^[A-Z][A-Z0-9-]{1,59}$"
KEY_PATTERN = r"^[A-Za-z0-9-]{8,64}$"
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorOut(ApiModel):
    error: str
    detail: str


class ContextOut(ApiModel):
    environment: Literal["prototype"]
    model: bool
    today: date
    catalog_revision: str
    note: str


class ProductOut(ApiModel):
    code: str
    name: str
    scope: str
    unit: str
    max_units: int
    project: bool = Field(description="Project cargo: the answer is a budget range, and a service end may be given")


class CustomerAccessIn(ApiModel):
    customer_code: str = Field(min_length=4, max_length=32, description="As printed on Kinward Freight documents")
    email: str = Field(min_length=3, max_length=254, description="An address registered on the account")


class GuestAccessIn(ApiModel):
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(min_length=1, max_length=100)
    company: str = Field(min_length=1, max_length=120)
    consent: Literal[True] = Field(description="Agrees that Kinward Freight uses the details to answer this request")
    website: str = Field(default="", max_length=200, description="Leave empty. Filled in only by bots.")


class ChallengeOut(ApiModel):
    challenge_id: str
    expires_in_seconds: int
    message: str


class VerifyIn(ApiModel):
    challenge_id: str = Field(min_length=8, max_length=64)
    code: str = Field(pattern=r"^\d{6}$")


class SessionOut(ApiModel):
    token: str
    door: Literal["customer", "guest"]
    label: str
    expires_at: AwareDatetime


class QuoteIn(ApiModel):
    product: str = Field(pattern=CODE_PATTERN)
    pickup: date
    service_end: date | None = None
    units: int = Field(ge=1, le=100)


class RequestOut(ApiModel):
    product: str
    pickup: date
    service_end: date
    units: int


class TermsOut(ApiModel):
    kind: Literal["firm", "budget"]
    currency: str
    amount: int | None = Field(description="Firm price in minor units, for example cents")
    low: int | None
    high: int | None
    accept_by: AwareDatetime | None
    assumptions: str | None
    data_as_of: date | None
    included_scope: str | None
    exclusions: str | None
    alternative_product: str | None


class AlternativeOut(ApiModel):
    product: str
    scope: str | None


class QuoteOut(ApiModel):
    reference: str
    version: int | None
    state: Literal["PROCESSING", "PUBLISHED", "EXPIRED_REQUOTE", "UNAVAILABLE", "REVIEW_REQUIRED"]
    door: Literal["customer", "guest"]
    request: RequestOut | None
    terms: TermsOut | None
    summary: str | None
    alternative: AlternativeOut | None
    document_url: str | None
    email: Literal["queued", "sent", "review"] | None
    can_accept: bool


class AcceptIn(ApiModel):
    purchase_order: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9 ./_-]{0,63}$")


class AcceptOut(ApiModel):
    status: Literal["BOOKED", "PROCESSING", "ONBOARDING_REQUIRED", "REQUOTE", "REVIEW_REQUIRED"]
    order_reference: str | None
    booking_number: str | None
    capacity: Literal["PENDING", "CONFIRMED"] | None
    reason: str | None
    message: str


class SessionRequired(PermissionError):
    pass


# Explicit descriptions keep the contract identical on every Python version;
# the standard library renamed the phrase for 422 in Python 3.13.
ERRORS = {
    401: {"model": ErrorOut, "description": "Access denied or no valid session"},
    404: {"model": ErrorOut, "description": "Quote not found for this access"},
    409: {"model": ErrorOut, "description": "Conflict with an earlier request"},
    422: {"model": ErrorOut, "description": "Invalid request"},
    429: {"model": ErrorOut, "description": "Too many requests"},
}


def error(status: int, code: str, detail: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse({"error": code, "detail": detail}, status_code=status, headers=headers)


def create_app(portal: QuotePortal, *, worker: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if worker:
            portal.start()
        yield
        portal.stop()

    app = FastAPI(
        title="Every Quote Has a Home · Quote API",
        version="1.0.0",
        summary="Customer door for firm quotes, budget ranges and bookings. Prototype with synthetic data.",
        openapi_url="/api/v1/openapi.json", docs_url=None, redoc_url=None, lifespan=lifespan,
    )
    if portal.settings.allowed_origins:
        app.add_middleware(
            CORSMiddleware, allow_origins=list(portal.settings.allowed_origins),
            allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        else:
            response.headers.setdefault("Content-Security-Policy", CSP)
        return response

    @app.exception_handler(RateLimited)
    async def limited(_: Request, exc: RateLimited):
        return error(429, "RATE_LIMITED", "Too many requests. Please try again later.",
                     {"Retry-After": str(exc.retry_after)})

    @app.exception_handler(AccessDenied)
    async def denied(_: Request, __: AccessDenied):
        return error(401, "ACCESS_DENIED", "The code is not valid. Request a new code.")

    @app.exception_handler(SessionRequired)
    async def session_required(_: Request, __: SessionRequired):
        return error(401, "SESSION_REQUIRED", "Please confirm your email address first.")

    @app.exception_handler(QuoteNotFound)
    @app.exception_handler(LookupError)
    async def not_found(_: Request, __: Exception):
        return error(404, "NOT_FOUND", "Quote not found.")

    @app.exception_handler(QuoteConflict)
    async def conflict(_: Request, exc: QuoteConflict):
        return error(409, "CONFLICT", str(exc))

    @app.exception_handler(PermissionError)
    async def forbidden(_: Request, __: PermissionError):
        return error(403, "FORBIDDEN", "This action is not available for this access.")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {"loc": (), "msg": "Invalid request"}
        where = ".".join(str(part) for part in first["loc"] if part not in {"body", "header"})
        return error(422, "INVALID_REQUEST", f"{where}: {first['msg']}" if where else first["msg"])

    @app.exception_handler(ValidationError)
    async def invalid_model(_: Request, exc: ValidationError):
        return error(422, "INVALID_REQUEST", exc.errors()[0]["msg"])

    @app.exception_handler(ValueError)
    async def invalid_value(_: Request, exc: ValueError):
        return error(422, "INVALID_REQUEST", str(exc))

    def address(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    def current_session(authorization: Annotated[str | None, Header()] = None) -> Session:
        scheme, _, token = (authorization or "").partition(" ")
        found = portal.identity.session(token.strip()) if scheme.lower() == "bearer" else None
        if found is None:
            raise SessionRequired()
        return found

    Key = Annotated[str, Header(alias="Idempotency-Key", pattern=KEY_PATTERN,
                                description="One value per user action; a retry repeats it")]
    Current = Annotated[Session, Depends(current_session)]

    @app.get("/api/v1/healthz", include_in_schema=False)
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/v1/context", response_model=ContextOut, tags=["catalog"])
    def context():
        return portal.context()

    @app.get("/api/v1/products", response_model=list[ProductOut], tags=["catalog"])
    def products():
        return portal.products()

    @app.post("/api/v1/access/customer", response_model=ChallengeOut, status_code=202, responses=ERRORS,
              tags=["access"], summary="Customer code: send a one-time code to a registered address")
    def access_customer(body: CustomerAccessIn, request: Request):
        challenge = portal.identity.start_customer(body.customer_code, body.email, address(request))
        portal.outbox.deliver()
        return ChallengeOut(
            challenge_id=challenge, expires_in_seconds=600,
            message="If the code and the address belong to an account, we have sent a six-digit code.",
        )

    @app.post("/api/v1/access/guest", response_model=ChallengeOut, status_code=202, responses=ERRORS,
              tags=["access"], summary="Guest: confirm the email address with a one-time code")
    def access_guest(body: GuestAccessIn, request: Request):
        if body.website:
            challenge = secrets.token_urlsafe(18)
        else:
            challenge = portal.identity.start_guest(body.email, body.name, body.company, address(request))
            portal.outbox.deliver()
        return ChallengeOut(challenge_id=challenge, expires_in_seconds=600,
                            message="We have sent a six-digit code to your email address.")

    @app.post("/api/v1/access/verify", response_model=SessionOut, responses=ERRORS, tags=["access"])
    def verify(body: VerifyIn, request: Request):
        token, session = portal.identity.verify(body.challenge_id, body.code, address(request))
        return SessionOut(token=token, door=session.door, label=session.label, expires_at=session.expires_at)

    @app.post("/api/v1/access/logout", status_code=204, tags=["access"])
    def logout(authorization: Annotated[str | None, Header()] = None):
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            portal.identity.revoke(token.strip())
        return Response(status_code=204)

    def to_request(body: QuoteIn) -> QuoteRequest:
        return QuoteRequest(product=body.product, pickup=body.pickup, service_end=body.service_end, units=body.units)

    @app.post("/api/v1/quotes", response_model=QuoteOut, responses=ERRORS, tags=["quotes"],
              summary="Price, archive, read back, then show and email")
    def create_quote(body: QuoteIn, session: Current, key: Key, request: Request):
        portal.identity.allow_quote(session, address(request))
        return portal.quote(session, key, to_request(body))

    @app.get("/api/v1/quotes/{reference}", response_model=QuoteOut, responses=ERRORS, tags=["quotes"])
    def read_quote(reference: str, session: Current):
        return portal.view(session, reference)

    @app.get("/api/v1/quotes/{reference}/document", responses={200: {"content": {"application/pdf": {}}}, **ERRORS},
             tags=["quotes"], summary="The archived customer PDF, byte for byte")
    def read_document(reference: str, session: Current):
        content = portal.document(session, reference)
        return Response(content, media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="Quote_{reference}.pdf"'})

    @app.post("/api/v1/quotes/{reference}/reoffer", response_model=QuoteOut, responses=ERRORS, tags=["quotes"],
              summary="New edition of an expired or changed quote, in the same quote family")
    def reoffer(reference: str, body: QuoteIn, session: Current, key: Key, request: Request):
        portal.identity.allow_quote(session, address(request))
        return portal.reoffer(session, reference, key, to_request(body))

    @app.post("/api/v1/quotes/{reference}/accept", response_model=AcceptOut, responses=ERRORS, tags=["bookings"],
              summary="Accept a firm quote. Customers book; guests start onboarding.")
    def accept(reference: str, body: AcceptIn, session: Current, key: Key):
        return portal.accept(session, reference, key, body.purchase_order)

    if WEB_DIST.is_dir():
        app.mount("/static/form", StaticFiles(directory=WEB_DIST), name="form")
    app.mount("/", StaticFiles(directory=PACKAGE / "static", html=True), name="host")
    return app


def openapi_document(portal: QuotePortal) -> dict:
    return jsonable_encoder(create_app(portal, worker=False).openapi())


__all__ = ["create_app", "openapi_document"]
