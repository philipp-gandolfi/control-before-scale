"""Release tests W01 to W04 for the customer door, plus the API rules around them."""

from datetime import timedelta
from email import message_from_bytes, policy
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
import time
import unittest
import warnings

from c2.archive import SimulatedArchive
from model.pricing import QuoteRequest
from portal.identity import Limits
from portal.mail import FileSink, MailNotSent
from portal.service import QuotePortal, Settings

with warnings.catch_warnings():
    warnings.simplefilter("ignore")  # Starlette's notice about its test client transport
    from fastapi.testclient import TestClient

from portal.api import create_app


CUSTOMER = {"customer_code": "ALPHA-24017", "email": "john.doe@alpha-model.example"}
GUEST = {"email": "ana.planner@gamma-model.example", "name": "Ana Planner", "company": "Gamma Model Projects",
         "consent": True}
FIRM = {"product": "HAM-HOU-FCL-PORT", "pickup": "2026-12-15", "units": 2}


class FlakySink(FileSink):
    def __init__(self, folder: Path):
        super().__init__(folder)
        self.calls: list[str] = []
        self.fail_with: Exception | None = None

    def send(self, message, key):
        self.calls.append(key)
        if self.fail_with is not None:
            failure, self.fail_with = self.fail_with, None
            raise failure
        super().send(message, key)


class PortalTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.data = Path(scratch.name)
        self.archive = SimulatedArchive()
        self.sink = FlakySink(self.data / "mail")
        self.build()

    def build(self, **settings):
        self.portal = QuotePortal(
            Settings(data_dir=self.data, **settings), quote_archive=self.archive, sink=self.sink,
        )
        self.client = TestClient(create_app(self.portal, worker=False))

    def mail(self, prefix: str) -> list:
        return [message_from_bytes(path.read_bytes(), policy=policy.default)
                for path in sorted((self.data / "mail").glob(f"{prefix}_*.eml"))]

    def code(self, challenge: str) -> str:
        message = message_from_bytes((self.data / "mail" / f"CODE_{challenge}.eml").read_bytes(), policy=policy.default)
        return re.search(r"\b(\d{6})\b", message.get_body(("plain",)).get_content()).group(1)

    def sign_in(self, door="customer", body=None) -> dict:
        started = self.client.post(f"/api/v1/access/{door}", json=body or (CUSTOMER if door == "customer" else GUEST))
        self.assertEqual(started.status_code, 202, started.text)
        challenge = started.json()["challenge_id"]
        verified = self.client.post("/api/v1/access/verify", json={"challenge_id": challenge, "code": self.code(challenge)})
        self.assertEqual(verified.status_code, 200, verified.text)
        return {"Authorization": f"Bearer {verified.json()['token']}"}

    def quote(self, headers, body=FIRM, key="quote-key-0001"):
        return self.client.post("/api/v1/quotes", json=body, headers={**headers, "Idempotency-Key": key})

    # W01 ------------------------------------------------------------------------------

    def test_w01_a_customer_code_opens_nothing_without_its_account_address(self):
        attempts = [
            {"customer_code": "ALPHA-24017", "email": "someone.else@alpha-model.example"},
            {"customer_code": "ALPHA-99999", "email": CUSTOMER["email"]},
        ]
        answers = []
        for body in attempts:
            started = self.client.post("/api/v1/access/customer", json=body)
            self.assertEqual(started.status_code, 202)
            answers.append(started.json()["message"])
            challenge = started.json()["challenge_id"]
            self.assertFalse((self.data / "mail" / f"CODE_{challenge}.eml").exists())
            for guess in ("000000", "123456"):
                refused = self.client.post("/api/v1/access/verify", json={"challenge_id": challenge, "code": guess})
                self.assertEqual((refused.status_code, refused.json()["error"]), (401, "ACCESS_DENIED"))
        registered = self.client.post("/api/v1/access/customer", json=CUSTOMER)
        self.assertEqual(set(answers), {registered.json()["message"]})
        self.assertTrue((self.data / "mail" / f"CODE_{registered.json()['challenge_id']}.eml").exists())

    def test_w01_one_time_code_works_once_expires_and_locks_after_five_tries(self):
        started = self.client.post("/api/v1/access/customer", json=CUSTOMER).json()["challenge_id"]
        code = self.code(started)
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(self.client.post("/api/v1/access/verify",
                                              json={"challenge_id": started, "code": wrong}).status_code, 401)
        locked = self.client.post("/api/v1/access/verify", json={"challenge_id": started, "code": code})
        self.assertEqual(locked.status_code, 401)
        fresh = self.client.post("/api/v1/access/customer", json=CUSTOMER).json()["challenge_id"]
        good = {"challenge_id": fresh, "code": self.code(fresh)}
        self.assertEqual(self.client.post("/api/v1/access/verify", json=good).status_code, 200)
        self.assertEqual(self.client.post("/api/v1/access/verify", json=good).status_code, 401)
        late = self.client.post("/api/v1/access/customer", json=CUSTOMER).json()["challenge_id"]
        clock = self.portal.clock
        self.portal.identity.clock = lambda: clock() + timedelta(minutes=11)
        expired = self.client.post("/api/v1/access/verify", json={"challenge_id": late, "code": self.code(late)})
        self.assertEqual(expired.status_code, 401)

    def test_w01_requests_for_codes_are_rate_limited(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/api/v1/access/customer", json=CUSTOMER).status_code, 202)
        limited = self.client.post("/api/v1/access/customer", json=CUSTOMER)
        self.assertEqual((limited.status_code, limited.json()["error"]), (429, "RATE_LIMITED"))
        self.assertIn("Retry-After", limited.headers)

    def test_w01_contract_rates_follow_the_account_not_the_typed_code(self):
        headers = self.sign_in()
        released = self.quote(headers).json()
        self.assertEqual((released["state"], released["terms"]["amount"]), ("PUBLISHED", 437000))
        self.assertEqual(self.client.post("/api/v1/quotes", json=FIRM,
                                          headers={"Idempotency-Key": "quote-key-0009"}).status_code, 401)

    # W02 ------------------------------------------------------------------------------

    def test_w02_guest_sees_only_the_standard_tariff_and_no_other_quotes(self):
        customer = self.sign_in()
        contract = self.quote(customer).json()
        guest = self.sign_in("guest")
        standard = self.quote(guest, key="quote-key-0002").json()
        self.assertEqual((standard["door"], standard["terms"]["amount"]), ("guest", 447000))
        self.assertNotEqual(standard["reference"], contract["reference"])
        for path in (f"/api/v1/quotes/{contract['reference']}", f"/api/v1/quotes/{contract['reference']}/document"):
            self.assertEqual(self.client.get(path, headers=guest).status_code, 404)
        other = self.sign_in("guest", {**GUEST, "email": "other.guest@delta-model.example"})
        self.assertEqual(self.client.get(f"/api/v1/quotes/{standard['reference']}", headers=other).status_code, 404)

    def test_w02_every_guest_quote_reaches_sales_once_including_lost_demand(self):
        guest = self.sign_in("guest")
        self.quote(guest, key="quote-key-0003")
        self.quote(guest, key="quote-key-0003")
        self.quote(guest, {"product": "HAM-HOU-FCL-DOOR", "pickup": "2026-12-15", "units": 1}, key="quote-key-0004")
        self.portal.work_once()
        leads = self.mail("LEAD")
        self.assertEqual(len(leads), 2)
        self.assertTrue(all(message["To"] == "model-sales@kinward-model.example" for message in leads))
        self.assertIn("UNAVAILABLE", "".join(message.get_body(("plain",)).get_content() for message in leads))

    def test_w02_the_honeypot_quietly_drops_bots(self):
        started = self.client.post("/api/v1/access/guest", json={**GUEST, "website": "http://spam.example"})
        self.assertEqual(started.status_code, 202)
        self.assertEqual(self.mail("CODE"), [])

    # W03 ------------------------------------------------------------------------------

    def test_w03_no_price_and_no_email_before_the_archive_is_confirmed(self):
        self.archive.fail_next_write("lost_ack", unconfirmed_reads=50)
        self.build(quote_deadline=0.3)
        headers = self.sign_in()
        pending = self.quote(headers).json()
        self.assertEqual((pending["state"], pending["terms"], pending["email"]), ("PROCESSING", None, None))
        self.portal.work_once()
        self.assertEqual(self.mail("QUOTE"), [])
        self.archive._unconfirmed_reads.clear()
        for _ in range(6):
            self.portal.work_once()
        released = self.client.get(f"/api/v1/quotes/{pending['reference']}", headers=headers).json()
        self.assertEqual((released["state"], released["email"]), ("PUBLISHED", "sent"))
        self.assertEqual(len(self.mail("QUOTE")), 1)

    def test_w03_the_email_carries_the_archived_pdf_and_goes_out_once(self):
        headers = self.sign_in()
        released = self.quote(headers).json()
        for _ in range(3):
            self.client.get(f"/api/v1/quotes/{released['reference']}", headers=headers)
            self.portal.work_once()
        self.quote(headers)
        messages = self.mail("QUOTE")
        self.assertEqual(len(messages), 1)
        self.assertEqual(self.sink.calls.count(f"QUOTE:{released['reference']}"), 1)
        attachment = next(messages[0].iter_attachments()).get_content()
        archived = next(item.content for item in self.archive.read(released["reference"]).matches[0].artifacts
                        if item.kind.value == "customer_pdf")
        served = self.client.get(released["document_url"], headers=headers).content
        self.assertEqual({sha256(attachment).hexdigest(), sha256(served).hexdigest()}, {sha256(archived).hexdigest()})
        self.assertIn("USD 4,370.00", messages[0].get_body(("plain",)).get_content())

    def test_w03_an_interrupted_send_is_never_repeated_on_its_own(self):
        headers = self.sign_in()
        self.sink.fail_with = RuntimeError("connection dropped after DATA")
        released = self.quote(headers).json()
        self.assertEqual(self.client.get(f"/api/v1/quotes/{released['reference']}", headers=headers).json()["email"],
                         "review")
        for _ in range(3):
            self.portal.work_once()
        self.assertEqual(self.sink.calls.count(f"QUOTE:{released['reference']}"), 1)
        self.assertEqual(self.portal.outbox.state(f"QUOTE:{released['reference']}"), "SEND_UNKNOWN")

    def test_w03_a_crash_while_sending_moves_the_message_to_review(self):
        self.sign_in()
        with self.portal.store.transaction() as db:
            db.execute("UPDATE portal_outbox SET state = 'SENDING'")
        self.build()
        self.assertEqual({self.portal.outbox.state(key) for key in self._keys()}, {"SEND_UNKNOWN"})

    def test_w03_a_known_failure_before_sending_waits_for_the_next_run(self):
        headers = self.sign_in()
        self.sink.fail_with = MailNotSent("server down")
        released = self.quote(headers).json()
        self.assertEqual(self.portal.outbox.state(f"QUOTE:{released['reference']}"), "PENDING")
        self.portal.work_once()
        self.assertEqual(self.portal.outbox.state(f"QUOTE:{released['reference']}"), "SENT")

    def _keys(self):
        with self.portal.store.transaction() as db:
            return [row["id"] for row in db.execute("SELECT id FROM portal_outbox")]

    # W04 ------------------------------------------------------------------------------

    def test_w04_a_customer_books_a_firm_quote_once(self):
        headers = self.sign_in()
        released = self.quote(headers).json()
        body, accept = {"purchase_order": "PO-7781"}, {**headers, "Idempotency-Key": "accept-key-0001"}
        booked = self.client.post(f"/api/v1/quotes/{released['reference']}/accept", json=body, headers=accept).json()
        again = self.client.post(f"/api/v1/quotes/{released['reference']}/accept", json=body, headers=accept).json()
        self.assertEqual((booked["status"], booked["capacity"]), ("BOOKED", "PENDING"))
        self.assertEqual(again["booking_number"], booked["booking_number"])
        self.portal.work_once()
        self.assertEqual(len(self.mail("BOOKING")), 1)

    def test_w04_a_guest_books_only_after_onboarding(self):
        guest = self.sign_in("guest")
        released = self.quote(guest).json()
        self.assertTrue(released["can_accept"])
        answer = self.client.post(f"/api/v1/quotes/{released['reference']}/accept", json={},
                                  headers={**guest, "Idempotency-Key": "accept-key-0002"}).json()
        self.assertEqual((answer["status"], answer["booking_number"]), ("ONBOARDING_REQUIRED", None))
        self.portal.work_once()
        onboarding = self.mail("ONBOARDING")
        self.assertEqual(len(onboarding), 1)
        self.assertIn("sanctions", onboarding[0].get_body(("plain",)).get_content())
        with self.portal.store.transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM order_booking").fetchone()[0], 0)

    def test_w04_budget_ranges_cannot_be_booked(self):
        headers = self.sign_in()
        budget = self.quote(headers, {"product": "RUHR-HOU-PROJECT", "pickup": "2027-04-15", "units": 2}).json()
        self.assertEqual((budget["terms"]["kind"], budget["can_accept"]), ("budget", False))
        answer = self.client.post(f"/api/v1/quotes/{budget['reference']}/accept", json={},
                                  headers={**headers, "Idempotency-Key": "accept-key-0003"}).json()
        self.assertEqual((answer["status"], answer["reason"]), ("REQUOTE", "BUDGET_QUOTE"))

    # API rules -----------------------------------------------------------------------

    def test_retries_with_the_same_key_return_the_same_quote(self):
        headers = self.sign_in()
        first, second = self.quote(headers).json(), self.quote(headers).json()
        self.assertEqual(first["reference"], second["reference"])
        changed = self.quote(headers, {**FIRM, "units": 3})
        self.assertEqual(changed.status_code, 409)

    def race(self, submit, starts=("start_quote", "start_quote_in")):
        """Two first requests with the same new key, both past the key check before either writes (GB-EQ09-01)."""
        for name in starts:
            original = getattr(self.portal.quotes, name, None)
            if original is None:
                continue

            def slow(*args, _original=original, **kwargs):
                created = _original(*args, **kwargs)
                time.sleep(0.3)   # widen the gap between the new intention and the stored key
                return created
            setattr(self.portal.quotes, name, slow)
        gate, answers, errors = Barrier(2), [], []

        def run():
            gate.wait()
            try:
                answers.append(submit())
            except Exception as error:  # noqa: BLE001 - collected and reported by the test
                errors.append(error)
        threads = [Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertEqual(errors, [])
        self.assertEqual(len({answer["reference"] for answer in answers}), 1)
        with self.portal.store.transaction() as db:
            counts = {table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                      for table in ("family", "intention", "edition", "portal_quote_request")}
        return counts

    def test_two_first_requests_with_one_new_key_leave_one_intention(self):
        token = self.sign_in()["Authorization"].removeprefix("Bearer ")
        session = self.portal.identity.session(token)
        request = QuoteRequest(product=FIRM["product"], pickup=FIRM["pickup"], units=FIRM["units"])
        counts = self.race(lambda: self.portal.quote(session, "race-key-2222", request))
        self.assertEqual(counts, {"family": 1, "intention": 1, "edition": 1, "portal_quote_request": 1})

    def test_two_first_reoffers_with_one_new_key_leave_one_intention(self):
        headers = self.sign_in()
        source = self.quote(headers).json()["reference"]
        session = self.portal.identity.session(headers["Authorization"].removeprefix("Bearer "))
        request = QuoteRequest(product=FIRM["product"], pickup=FIRM["pickup"], units=3)
        counts = self.race(lambda: self.portal.reoffer(session, source, "race-key-3333", request),
                           starts=("start_reoffer", "start_reoffer_in"))
        self.assertEqual(counts, {"family": 1, "intention": 2, "edition": 2, "portal_quote_request": 2})

    def test_unavailable_scope_explains_the_reason_and_the_alternative(self):
        headers = self.sign_in()
        answer = self.quote(headers, {"product": "HAM-HOU-FCL-DOOR", "pickup": "2026-12-15", "units": 1}).json()
        self.assertEqual(answer["state"], "UNAVAILABLE")
        self.assertIn("destination delivery", answer["summary"])
        self.assertEqual(answer["alternative"]["product"], "HAM-HOU-FCL-PORT")

    def test_invalid_input_gets_a_readable_error(self):
        headers = {**self.sign_in(), "Idempotency-Key": "quote-key-0005"}
        cases = [
            ({**FIRM, "units": 0}, "units"),
            ({**FIRM, "product": "lower-case"}, "product"),
            ({**FIRM, "service_end": "2026-12-01"}, "Service window ends before pickup"),
        ]
        for body, expected in cases:
            answer = self.client.post("/api/v1/quotes", json=body, headers=headers)
            with self.subTest(expected=expected):
                self.assertEqual((answer.status_code, answer.json()["error"]), (422, "INVALID_REQUEST"))
                self.assertIn(expected, answer.json()["detail"])
        missing = self.client.post("/api/v1/quotes", json=FIRM, headers={"Authorization": headers["Authorization"]})
        self.assertEqual(missing.status_code, 422)

    def test_security_headers_and_the_published_contract(self):
        page = self.client.get("/")
        self.assertIn("default-src 'self'", page.headers["content-security-policy"])
        self.assertEqual(page.headers["x-content-type-options"], "nosniff")
        api = self.client.get("/api/v1/products")
        self.assertEqual(api.headers["cache-control"], "no-store")
        self.assertEqual(len(api.json()), 4)
        contract = self.client.get("/api/v1/openapi.json").json()
        self.assertEqual(contract["openapi"], "3.1.0")
        saved = Path(__file__).resolve().parents[2] / "contracts" / "EQ_C4_Quote_API_v1.0.openapi.json"
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8")), contract,
                         "Regenerate the contract: python -m portal --openapi contracts/EQ_C4_Quote_API_v1.0.openapi.json")

    def test_guest_contact_data_is_deleted_after_the_retention_period(self):
        guest = self.sign_in("guest")
        self.quote(guest)
        self.portal.work_once()
        clock = self.portal.clock
        self.portal.identity.clock = lambda: clock() + timedelta(days=31)
        self.assertEqual(self.portal.identity.purge(timedelta(days=30)), 1)
        with self.portal.store.transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM portal_guest").fetchone()[0], 0)
            remaining = db.execute("SELECT COUNT(*) FROM portal_outbox WHERE recipient = ?", (GUEST["email"],))
            self.assertEqual(remaining.fetchone()[0], 0)

    def test_limits_apply_to_quotes_per_session(self):
        self.build(limits=Limits(quotes_per_session=2))
        headers = self.sign_in()
        for index in range(2):
            self.assertEqual(self.quote(headers, key=f"quote-key-10{index}").status_code, 200)
        self.assertEqual(self.quote(headers, key="quote-key-0102").status_code, 429)


if __name__ == "__main__":
    unittest.main()
