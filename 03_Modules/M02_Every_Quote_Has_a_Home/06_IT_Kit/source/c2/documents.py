"""Build distinct customer and pricing artifacts before an archive write."""

from dataclasses import asdict
from datetime import UTC, date, datetime
from hashlib import sha256
from io import BytesIO
import json
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from model.catalog import is_guest
from model.pricing import RULE_REVISION, Price

from .records import CustomerCoverage, Intention, QuoteKey


def canonical_json(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest(content: bytes) -> str:
    return sha256(content).hexdigest()


MONTHS = ("Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")


def format_money(currency: str, minor: int) -> str:
    """US format with the currency code, for example USD 4,370.00."""
    return f"{currency} {minor // 100:,}.{minor % 100:02d}"


def format_date(value: date) -> str:
    """AP style, for example Dec. 15, 2026 or April 15, 2027."""
    return f"{MONTHS[value.month - 1]} {value.day}, {value.year}"


def format_time(value: datetime) -> str:
    """AP style without :00, for example noon, 9 a.m. or 4:40 p.m."""
    if (value.hour, value.minute) == (12, 0):
        return "noon"
    if (value.hour, value.minute) == (0, 0):
        return "midnight"
    hour = value.hour % 12 or 12
    minutes = f":{value.minute:02d}" if value.minute else ""
    return f"{hour}{minutes} {'a.m.' if value.hour < 12 else 'p.m.'}"


def format_period(start: str, end: str) -> str:
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return format_date(first) if first == last else f"{format_date(first)} to {format_date(last)}"


def customer_pdf(key: QuoteKey, request: dict, terms: dict) -> bytes:
    """Render from the C1 customer-field projection and scoped quote metadata."""
    output = BytesIO()
    canvas = Canvas(output, pagesize=LETTER, invariant=1, pageCompression=1)
    canvas.setTitle(f"Kinward Freight Quote {key.reference}")
    canvas.setAuthor("Every Quote Has a Home")
    navy = colors.HexColor("#183650")
    slate = colors.HexColor("#56677A")
    blue = colors.HexColor("#007DBA")
    styles = {
        "label": ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=9, leading=13, textColor=blue),
        "heading": ParagraphStyle("heading", fontName="Helvetica-Bold", fontSize=27, leading=33, textColor=navy),
        "figure": ParagraphStyle("figure", fontName="Helvetica-Bold", fontSize=23, leading=29, textColor=navy),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=11, leading=16, textColor=navy),
        "detail": ParagraphStyle("detail", fontName="Helvetica", fontSize=10, leading=15, textColor=slate),
    }
    left, width, page_height = 56, LETTER[0] - 112, LETTER[1]
    y = page_height - 62

    def line(text: str, style: str, gap: int = 8) -> None:
        nonlocal y
        paragraph = Paragraph(escape(text), styles[style])
        _, height = paragraph.wrap(width, y)
        if y - height < 66:
            canvas.showPage()
            y = page_height - 62
        y -= height
        paragraph.drawOn(canvas, left, y)
        y -= gap

    def section(label: str, text: str) -> None:
        line(label, "label", gap=2)
        line(text, "body", gap=16)

    line("KINWARD FREIGHT · MODEL EXAMPLE", "label", gap=10)
    if terms["kind"] == "firm":
        line("Firm Quote", "heading", gap=14)
        figure = format_money(terms["currency"], terms["amount"])
    else:
        line("Project Budget Estimate", "heading", gap=14)
        lower = format_money(terms["currency"], terms["low"])
        upper = format_money(terms["currency"], terms["high"])
        figure = f"{lower} to {upper}"
    line(figure, "figure", gap=6)
    budget = terms["kind"] == "budget"
    holder = "Guest inquiry, standard tariff" if is_guest(key.scope.organization) else key.scope.organization
    line(f"{key.reference} · Edition {key.version} · {holder}", "detail", gap=8 if budget else 27)
    if budget:
        line("Non-binding estimate for your budget planning.", "body", gap=22)
    section("SCOPE", terms["included_scope"])
    section(
        "SHIPMENT",
        f"{request['product']} · Quantity {request['units']} · {format_period(request['pickup'], request['service_end'])}",
    )
    if terms["accept_by"]:
        cutoff = datetime.fromisoformat(terms["accept_by"]).astimezone(UTC)
        section("ACCEPT BY", f"{format_date(cutoff.date())}, {format_time(cutoff)} UTC")
    if terms["data_as_of"]:
        section("DATA AS OF", format_date(date.fromisoformat(terms["data_as_of"])))
    if terms["assumptions"]:
        section("ASSUMPTIONS", terms["assumptions"])
    if terms["exclusions"]:
        section("EXCLUSIONS", terms["exclusions"])
    line("Synthetic test data for technical acceptance.", "detail")
    canvas.save()
    return output.getvalue()


def pricing_snapshot(
    key: QuoteKey, intention: Intention, attempt_id: str, input_hash: str,
    request: dict, price: Price, pricing_at: str, catalog_revision: str,
    *, coverage: CustomerCoverage | None = None,
) -> bytes:
    snapshot = {
        "schema_revision": "EQ-C2-PRICING-0.1",
        "identity": {
            "schema_revision": "EQ-C2-A03-0.1",
            "organization": key.scope.organization,
            "business_area": key.scope.business_area,
            "family_id": key.family_id,
            "intention_id": intention.id,
            "intention_origin": intention.origin,
            "attempt_id": attempt_id,
            "input_sha256": input_hash,
        },
        "reference": key.reference,
        "version": key.version,
        "request": request,
        "pricing_at": pricing_at,
        "catalog_revision": catalog_revision,
        "rule_revision": RULE_REVISION,
        "calculation": price.snapshot(),
    }
    if coverage is not None:
        snapshot["customer_coverage"] = asdict(coverage)
    return canonical_json(snapshot)
