"""C7 identity: a customer code bound to an account, or a verified guest email.

A customer code is printed on invoices and documents, so it is an identifier,
never a password. It opens the contract tariff only together with a one-time
code sent to an address registered on that account. Guests verify their email
and always get the standard tariff. Every answer to an access request looks
the same, so the door does not reveal which codes or addresses exist.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
import hmac
import json
from pathlib import Path
import re
import secrets
import sqlite3
from typing import Callable, Literal

from c2.records import Scope

from .mail import Message, enqueue
from .store import PortalStore


CUSTOMER_CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{3,31}$")
EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
CODE = re.compile(r"^\d{6}$")
BUSINESS_AREA = "MODEL-KINWARD-TEST"
MAX_ATTEMPTS = 5


class AccessDenied(PermissionError):
    """The code is wrong, used, expired or was never valid. The reason stays internal."""


class RateLimited(RuntimeError):
    def __init__(self, retry_after: int):
        super().__init__("Too many requests")
        self.retry_after = retry_after


@dataclass(frozen=True)
class Limits:
    challenges_per_email: int = 5
    challenges_per_address: int = 20
    verifications_per_address: int = 30
    quotes_per_session: int = 30
    quotes_per_address: int = 120
    window: timedelta = timedelta(hours=1)


@dataclass(frozen=True)
class Session:
    door: Literal["customer", "guest"]
    scope: Scope
    email: str
    label: str
    expires_at: datetime
    token_hash: str


def normalize_email(value: str) -> str:
    value = value.strip()
    if len(value) > 254 or not EMAIL.match(value):
        raise ValueError("Enter a valid email address")
    local, domain = value.rsplit("@", 1)
    return f"{local}@{domain.lower()}"


def token_digest(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def allow(db: sqlite3.Connection, bucket: str, limit: int, window: timedelta, now: datetime) -> bool:
    cutoff = (now - window).isoformat()
    db.execute("DELETE FROM portal_rate_event WHERE bucket = ? AND at <= ?", (bucket, cutoff))
    count = db.execute("SELECT COUNT(*) FROM portal_rate_event WHERE bucket = ?", (bucket,)).fetchone()[0]
    if count >= limit:
        return False
    db.execute("INSERT INTO portal_rate_event (bucket, at) VALUES (?, ?)", (bucket, now.isoformat()))
    return True


class Identity:
    def __init__(
        self, store: PortalStore, secret: bytes, clock: Callable[[], datetime], *,
        sender_note: str, code_lifetime: timedelta = timedelta(minutes=10),
        session_lifetime: timedelta = timedelta(hours=4), limits: Limits = Limits(),
    ):
        if len(secret) < 32:
            raise ValueError("The signing secret needs at least 32 bytes")
        self.store = store
        self.secret = secret
        self.clock = clock
        self.sender_note = sender_note
        self.code_lifetime = code_lifetime
        self.session_lifetime = session_lifetime
        self.limits = limits

    def load_accounts(self, path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        with self.store.transaction() as db:
            for account in data["accounts"]:
                code = account["customer_code"]
                if not CUSTOMER_CODE.match(code):
                    raise ValueError(f"Invalid customer code {code}")
                db.execute(
                    """
                    INSERT INTO portal_account (customer_code, organization, business_area, company)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (customer_code) DO UPDATE SET organization = excluded.organization,
                        business_area = excluded.business_area, company = excluded.company
                    """,
                    (code, account["organization"], account["business_area"], account["company"]),
                )
                db.execute("DELETE FROM portal_account_user WHERE customer_code = ?", (code,))
                for email in account["users"]:
                    db.execute(
                        "INSERT INTO portal_account_user (customer_code, email) VALUES (?, ?)",
                        (code, normalize_email(email).lower()),
                    )

    def start_customer(self, customer_code: str, email: str, address: str) -> str:
        code = customer_code.strip().upper()
        email = normalize_email(email)
        if not CUSTOMER_CODE.match(code):
            raise ValueError("Enter the customer code as printed on your Kinward Freight documents")
        with self.store.transaction() as db:
            self._limit_challenge(db, email, address)
            match = db.execute(
                """
                SELECT a.company FROM portal_account AS a
                JOIN portal_account_user AS u ON u.customer_code = a.customer_code
                WHERE a.customer_code = ? AND u.email = ?
                """,
                (code, email.lower()),
            ).fetchone()
            return self._challenge(db, "customer", email, customer_code=code, send=match is not None)

    def start_guest(self, email: str, name: str, company: str, address: str) -> str:
        email = normalize_email(email)
        name, company = " ".join(name.split()), " ".join(company.split())
        if not 1 <= len(name) <= 100 or not 1 <= len(company) <= 120:
            raise ValueError("Enter your name and company")
        with self.store.transaction() as db:
            self._limit_challenge(db, email, address)
            return self._challenge(db, "guest", email, guest_name=name, guest_company=company, send=True)

    def verify(self, challenge_id: str, code: str, address: str) -> tuple[str, Session]:
        # The attempt counter must survive a wrong code, so the transaction always
        # commits and the refusal is raised afterwards.
        now = self.clock()
        limited, outcome = False, None
        with self.store.transaction() as db:
            if not allow(db, f"verify:address:{address}", self.limits.verifications_per_address,
                         self.limits.window, now):
                limited = True
            else:
                outcome = self._redeem(db, challenge_id, code, now)
        if limited:
            raise RateLimited(int(self.limits.window.total_seconds()))
        if outcome is None:
            raise AccessDenied("Code not accepted")
        return outcome

    def _redeem(self, db: sqlite3.Connection, challenge_id: str, code: str, now: datetime) -> tuple[str, Session] | None:
        row = db.execute("SELECT * FROM portal_challenge WHERE id = ?", (challenge_id,)).fetchone()
        if row is None:
            return None
        db.execute("UPDATE portal_challenge SET attempts = attempts + 1 WHERE id = ?", (challenge_id,))
        usable = (
            row["code_hash"] is not None and row["used_at"] is None
            and row["attempts"] < MAX_ATTEMPTS and now < datetime.fromisoformat(row["expires_at"])
            and CODE.match(code or "") is not None
        )
        if not usable or not hmac.compare_digest(row["code_hash"], self._code_hash(challenge_id, code)):
            return None
        db.execute("UPDATE portal_challenge SET used_at = ? WHERE id = ?", (now.isoformat(), challenge_id))
        if row["door"] == "customer":
            account = db.execute(
                """
                SELECT a.* FROM portal_account AS a
                JOIN portal_account_user AS u ON u.customer_code = a.customer_code
                WHERE a.customer_code = ? AND u.email = ?
                """,
                (row["customer_code"], row["email"].lower()),
            ).fetchone()
            if account is None:
                return None
            scope, label = Scope(account["organization"], account["business_area"]), account["company"]
        else:
            scope, label = Scope(self._guest(db, row, now), BUSINESS_AREA), "Guest"
        token = secrets.token_urlsafe(32)
        expires = now + self.session_lifetime
        db.execute(
            """
            INSERT INTO portal_session (token_hash, door, organization, business_area, email, label,
                created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (token_digest(token), row["door"], *scope.parameters(), row["email"], label,
             now.isoformat(), expires.isoformat()),
        )
        return token, Session(row["door"], scope, row["email"], label, expires, token_digest(token))

    def session(self, token: str) -> Session | None:
        if not token or len(token) > 128:
            return None
        with self.store.transaction() as db:
            row = db.execute("SELECT * FROM portal_session WHERE token_hash = ?", (token_digest(token),)).fetchone()
        if row is None or row["revoked_at"] is not None:
            return None
        expires = datetime.fromisoformat(row["expires_at"])
        if self.clock() >= expires:
            return None
        return Session(row["door"], Scope(row["organization"], row["business_area"]), row["email"],
                       row["label"], expires, row["token_hash"])

    def revoke(self, token: str) -> None:
        with self.store.transaction() as db:
            db.execute("UPDATE portal_session SET revoked_at = ? WHERE token_hash = ?",
                       (self.clock().isoformat(), token_digest(token)))

    def allow_quote(self, session: Session, address: str) -> None:
        now = self.clock()
        with self.store.transaction() as db:
            if not (
                allow(db, f"quote:session:{session.token_hash[:24]}", self.limits.quotes_per_session,
                      self.limits.window, now)
                and allow(db, f"quote:address:{address}", self.limits.quotes_per_address, self.limits.window, now)
            ):
                raise RateLimited(int(self.limits.window.total_seconds()))

    def purge(self, guest_retention: timedelta) -> int:
        """Delete guest contact data and stale access records after the retention period."""
        now = self.clock()
        cutoff = (now - guest_retention).isoformat()
        with self.store.transaction() as db:
            stale = [row["email"] for row in db.execute(
                "SELECT email FROM portal_guest WHERE last_seen_at <= ?", (cutoff,))]
            for email in stale:
                db.execute(
                    "UPDATE portal_outbox SET recipient = 'redacted', body = '' WHERE recipient = ? AND state <> 'PENDING'",
                    (email,),
                )
            db.execute("DELETE FROM portal_guest WHERE last_seen_at <= ?", (cutoff,))
            db.execute("DELETE FROM portal_challenge WHERE expires_at <= ?", (cutoff,))
            db.execute("DELETE FROM portal_session WHERE expires_at <= ?", (now.isoformat(),))
            return len(stale)

    def _limit_challenge(self, db: sqlite3.Connection, email: str, address: str) -> None:
        now, window = self.clock(), self.limits.window
        if not (
            allow(db, f"challenge:email:{email.lower()}", self.limits.challenges_per_email, window, now)
            and allow(db, f"challenge:address:{address}", self.limits.challenges_per_address, window, now)
        ):
            raise RateLimited(int(window.total_seconds()))

    def _challenge(
        self, db: sqlite3.Connection, door: str, email: str, *, send: bool, customer_code: str | None = None,
        guest_name: str | None = None, guest_company: str | None = None,
    ) -> str:
        now = self.clock()
        challenge = secrets.token_urlsafe(18)
        code = f"{secrets.randbelow(1_000_000):06d}"
        db.execute(
            """
            INSERT INTO portal_challenge (id, door, email, customer_code, guest_name, guest_company,
                code_hash, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (challenge, door, email, customer_code, guest_name, guest_company,
             self._code_hash(challenge, code) if send else None, now.isoformat(),
             (now + self.code_lifetime).isoformat()),
        )
        if send:
            minutes = int(self.code_lifetime.total_seconds() // 60)
            enqueue(db, Message(
                key=f"CODE:{challenge}", kind="CODE", recipient=email,
                subject="Your verification code",
                body=(
                    f"Your verification code is {code}.\n\n"
                    f"It works once and expires in {minutes} minutes. If you did not ask for it, "
                    "you can ignore this email.\n\n" + self.sender_note
                ),
            ), now)
        return challenge

    def _guest(self, db: sqlite3.Connection, challenge: sqlite3.Row, now: datetime) -> str:
        found = db.execute("SELECT id FROM portal_guest WHERE email = ?", (challenge["email"].lower(),)).fetchone()
        if found is not None:
            db.execute(
                "UPDATE portal_guest SET name = ?, company = ?, last_seen_at = ? WHERE id = ?",
                (challenge["guest_name"], challenge["guest_company"], now.isoformat(), found["id"]),
            )
            return found["id"]
        guest = f"GUEST-{secrets.token_hex(6).upper()}"
        db.execute(
            "INSERT INTO portal_guest (id, email, name, company, created_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?)",
            (guest, challenge["email"].lower(), challenge["guest_name"], challenge["guest_company"],
             now.isoformat(), now.isoformat()),
        )
        return guest

    def _code_hash(self, challenge: str, code: str) -> str:
        return hmac.new(self.secret, f"{challenge}:{code}".encode("utf-8"), sha256).hexdigest()
