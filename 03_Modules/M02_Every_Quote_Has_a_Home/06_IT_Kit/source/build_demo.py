"""Build the offline demo from a recorded run of the prototype customer door.

The script starts the prototype in-process with a fresh data folder and sends
the same HTTP requests a browser sends. It records every answer and what
happened behind the form: tariff, archive steps, read-back, emails. The HTML
page then runs the real web component against that recording. It needs no
server and no network.

    python build_demo.py OUTPUT_FOLDER --trace RECORDING.json
"""

import argparse
import base64
from email import message_from_bytes, policy
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import warnings

from c2.records import VerifiedActor

from portal.api import create_app
from portal.service import QuotePortal, Settings

with warnings.catch_warnings():
    warnings.simplefilter("ignore")  # Starlette's notice about its test client transport
    from fastapi.testclient import TestClient


HERE = Path(__file__).resolve().parent
BUNDLE = HERE / "web" / "dist" / "eq-quote-form.js"
TEMPLATE = HERE / "demo_template.html"
CUSTOMER = {"customer_code": "ALPHA-24017", "email": "john.doe@alpha-model.example"}
GUEST = {"email": "ana.planner@gamma-model.example", "name": "Ana Planner", "company": "Gamma Model Projects",
         "consent": True}
SHIPMENTS = [
    {"product": product, "pickup": "2026-12-15", "service_end": None, "units": units}
    for product in ("HAM-HOU-FCL-PORT", "HAM-HOU-FCL-DOOR", "RTM-HOU-FCL-PORT") for units in (1, 2, 3)
] + [
    {"product": "RUHR-HOU-PROJECT", "pickup": pickup, "service_end": None, "units": units}
    for pickup in ("2026-12-15", "2027-04-15") for units in (1, 2, 3)
]


def read_mail(folder: Path, name: str):
    return message_from_bytes((folder / name).read_bytes(), policy=policy.default)


class Recording:
    def __init__(self, data: Path):
        self.data = data
        self.portal = QuotePortal(Settings(data_dir=data))
        self.client = TestClient(create_app(self.portal, worker=False))
        self.steps: dict[str, list[str]] = {}
        original = self.portal.quotes.archive_step

        def traced(reference):
            state = original(reference)
            self.steps.setdefault(reference, []).append(state.value)
            return state

        self.portal.quotes.archive_step = traced

    def sign_in(self, door: str) -> dict:
        body = CUSTOMER if door == "customer" else GUEST
        started = self.client.post(f"/api/v1/access/{door}", json=body)
        challenge = started.json()["challenge_id"]
        message = read_mail(self.data / "mail", f"CODE_{challenge}.eml")
        code = re.search(r"code is (\d{6})", message.get_body(("plain",)).get_content()).group(1)
        session = self.client.post("/api/v1/access/verify", json={"challenge_id": challenge, "code": code}).json()
        self.client.headers["Authorization"] = f"Bearer {session['token']}"
        session["token"] = f"demo-session-{door}"
        return {"challenge": {**started.json(), "challenge_id": f"demo-challenge-{door}"}, "code": code,
                "session": session, "email": body["email"]}

    def behind(self, door: str, reference: str, response: dict, email: str) -> dict:
        outbox = {}
        with self.portal.store.transaction() as db:
            for row in db.execute("SELECT id, kind, recipient, state FROM portal_outbox WHERE reference = ?", (reference,)):
                outbox[row["kind"]] = {"to": row["recipient"], "state": row["state"]}
        facts = {
            "tariff": "standard tariff (guest)" if door == "guest" else "contract rates of MODEL-ALPHA where they exist",
            "archive_steps": self.steps.get(reference, []),
            "emails": outbox,
        }
        if response["state"] == "PUBLISHED":
            scope = self.portal.identity.session(self.client.headers["Authorization"].split()[1]).scope
            timing = self.portal.quotes.timing(VerifiedActor(scope, "pricing"), reference)
            facts["released_after_ms"] = round(timing.elapsed_ms, 1)
        return facts


def capture(output: Path) -> dict:
    with TemporaryDirectory() as scratch:
        data = Path(scratch)
        run = Recording(data)
        documents = output / "sample_documents"
        documents.mkdir()
        recorded = {
            "recorded": "prototype run on the model day, replayed offline",
            "model_day": run.portal.context()["today"],
            "catalog_revision": run.portal.catalog.revision,
            "context": run.portal.context(),
            "products": run.client.get("/api/v1/products").json(),
            "doors": {}, "quotes": [], "views": {}, "documents": {}, "accepts": {},
        }
        wrong = run.client.post("/api/v1/access/verify", json={"challenge_id": "demo-unknown-0001", "code": "000000"})
        recorded["wrong_code"] = {"status": wrong.status_code, "body": wrong.json()}
        samples = {}
        for door in ("customer", "guest"):
            access = run.sign_in(door)
            recorded["doors"][door] = access
            for index, shipment in enumerate(SHIPMENTS):
                body = {key: value for key, value in shipment.items() if value is not None}
                answer = run.client.post("/api/v1/quotes", json=body,
                                         headers={"Idempotency-Key": f"demo-{door}-{index:04d}"})
                assert answer.status_code == 200, answer.text
                quote = answer.json()
                reference = quote["reference"]
                run.portal.work_once()
                quote = run.client.get(f"/api/v1/quotes/{reference}").json()
                recorded["quotes"].append({"door": door, "body": shipment, "response": quote,
                                           "behind": run.behind(door, reference, quote, access["email"])})
                recorded["views"][reference] = quote
                if quote["document_url"]:
                    pdf = run.client.get(quote["document_url"]).content
                    recorded["documents"][reference] = base64.b64encode(pdf).decode("ascii")
                    samples.setdefault((door, quote["terms"]["kind"], shipment["units"], shipment["pickup"]), pdf)
                if quote["can_accept"]:
                    accepted = run.client.post(f"/api/v1/quotes/{reference}/accept",
                                               json={"purchase_order": None},
                                               headers={"Idempotency-Key": f"demo-accept-{door}-{index:04d}"}).json()
                    run.portal.work_once()
                    recorded["accepts"][reference] = accepted
            del run.client.headers["Authorization"]
        run.portal.work_once()

        mail = data / "mail"
        (documents / "Firm_Quote_Customer_Contract_Rate.pdf").write_bytes(samples["customer", "firm", 2, "2026-12-15"])
        (documents / "Firm_Quote_Guest_Standard_Tariff.pdf").write_bytes(samples["guest", "firm", 2, "2026-12-15"])
        (documents / "Project_Budget_Range.pdf").write_bytes(samples["customer", "budget", 2, "2027-04-15"])
        for prefix, target in (("QUOTE_", "Email_Quote_to_Customer.eml"), ("LEAD_", "Email_Sales_Lead.eml"),
                               ("ONBOARDING_", "Email_Onboarding_Request.eml"), ("BOOKING_", "Email_Booking_Confirmed.eml")):
            first = sorted(mail.glob(f"{prefix}*.eml"))[0]
            shutil.copyfile(first, documents / target)
        recorded["emails_total"] = {kind: len(list(mail.glob(f"{kind}_*.eml")))
                                    for kind in ("CODE", "QUOTE", "LEAD", "ONBOARDING", "BOOKING")}
        return recorded


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path, help="New folder for the HTML demo and its sample documents")
    parser.add_argument("--trace", type=Path, required=True, help="Path for the recording as JSON")
    args = parser.parse_args()
    args.output.mkdir()
    recorded = capture(args.output)
    args.trace.write_text(json.dumps(recorded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    template = TEMPLATE.read_text(encoding="utf-8")
    for token in ("__RECORDING__", "__COMPONENT__"):
        if template.count(token) != 1:
            raise ValueError(f"Expected exactly one {token} in the demo template")
    recording = json.dumps(recorded, ensure_ascii=False).replace("<", "\\u003c")
    component = BUNDLE.read_text(encoding="utf-8")
    if "</script" in component.lower():
        raise ValueError("The component bundle cannot be inlined safely")
    page = template.replace("__RECORDING__", recording).replace("__COMPONENT__", component)
    (args.output / "Every_Quote_Demo.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
