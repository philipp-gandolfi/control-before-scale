"""K02 load test: at least 9 of 10 quotes priced, archived, read back and shown within 10 seconds.

    python -m portal.loadtest                         # in-process, fresh data folder
    python -m portal.loadtest --quotes 200 --concurrency 20
    python -m portal.loadtest --url http://127.0.0.1:8000 --mail-dir portal-data/mail

Time is measured at the client, from sending the request to receiving the
released price. That is the customer's wait, archive and read-back included.
"""

import argparse
import asyncio
from email import message_from_bytes, policy
import json
from pathlib import Path
import re
import statistics
import sys
from tempfile import TemporaryDirectory
import time

import httpx

from .api import create_app
from .identity import Limits
from .service import QuotePortal, Settings


TARGET_SECONDS = 10.0
TARGET_SHARE = 0.9
SHIPMENTS = [
    {"product": "HAM-HOU-FCL-PORT", "pickup": "2026-12-15", "units": units} for units in (1, 2, 3, 4)
] + [{"product": "RTM-HOU-FCL-PORT", "pickup": "2026-12-16", "units": units} for units in (1, 2)]


def read_code(mail_dir: Path, challenge: str, wait: float = 5.0) -> str:
    path = mail_dir / f"CODE_{challenge}.eml"
    stop = time.monotonic() + wait
    while not path.exists():
        if time.monotonic() > stop:
            raise RuntimeError("No verification email arrived in the mail folder")
        time.sleep(0.05)
    body = message_from_bytes(path.read_bytes(), policy=policy.default).get_body(("plain",)).get_content()
    return re.search(r"\b(\d{6})\b", body).group(1)


async def sign_in(client: httpx.AsyncClient, mail_dir: Path, number: int) -> str:
    if number % 2 == 0:
        start = await client.post("/api/v1/access/customer", json={
            "customer_code": "ALPHA-24017", "email": "john.doe@alpha-model.example"})
    else:
        start = await client.post("/api/v1/access/guest", json={
            "email": f"load.test.{number:03d}@gamma-model.example", "name": "Load Test",
            "company": "Gamma Model Projects", "consent": True})
    start.raise_for_status()
    challenge = start.json()["challenge_id"]
    code = await asyncio.to_thread(read_code, mail_dir, challenge)
    verified = await client.post("/api/v1/access/verify", json={"challenge_id": challenge, "code": code})
    verified.raise_for_status()
    return verified.json()["token"]


async def measure(client: httpx.AsyncClient, mail_dir: Path, quotes: int, concurrency: int) -> dict:
    sessions = [await sign_in(client, mail_dir, number) for number in range(max(2, -(-quotes // 25)))]
    gate = asyncio.Semaphore(concurrency)
    timings: list[float] = []
    failures: list[str] = []

    async def one(index: int) -> None:
        body = SHIPMENTS[index % len(SHIPMENTS)]
        headers = {"Authorization": f"Bearer {sessions[index % len(sessions)]}",
                   "Idempotency-Key": f"k02-load-{index:06d}"}
        async with gate:
            started = time.perf_counter()
            response = await client.post("/api/v1/quotes", json=body, headers=headers)
            elapsed = time.perf_counter() - started
        if response.status_code == 200 and response.json()["state"] == "PUBLISHED":
            timings.append(elapsed)
        else:
            failures.append(f"{response.status_code} {response.text[:120]}")

    await asyncio.gather(*(one(index) for index in range(quotes)))
    within = sum(seconds <= TARGET_SECONDS for seconds in timings)
    ordered = sorted(timings) or [0.0]
    return {
        "quotes": quotes, "concurrency": concurrency, "released": len(timings), "failures": len(failures),
        "within_10_seconds": within, "share_within_10_seconds": round(within / quotes, 4),
        "p50_ms": round(statistics.median(ordered) * 1000, 1),
        "p90_ms": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.9))] * 1000, 1),
        "max_ms": round(ordered[-1] * 1000, 1),
        "target_met": within >= TARGET_SHARE * quotes,
        "failure_examples": failures[:3],
    }


async def run(quotes: int, concurrency: int, url: str | None, mail_dir: Path | None) -> dict:
    if url:
        if mail_dir is None:
            raise SystemExit("--mail-dir is needed with --url to read the verification codes")
        async with httpx.AsyncClient(base_url=url, timeout=30) as client:
            return await measure(client, mail_dir, quotes, concurrency)
    with TemporaryDirectory() as scratch:
        limits = Limits(quotes_per_session=100_000, quotes_per_address=100_000, challenges_per_email=10_000,
                        challenges_per_address=10_000, verifications_per_address=10_000)
        portal = QuotePortal(Settings(data_dir=Path(scratch), limits=limits))
        transport = httpx.ASGITransport(app=create_app(portal, worker=False))
        async with httpx.AsyncClient(transport=transport, base_url="http://portal", timeout=30) as client:
            result = await measure(client, Path(scratch) / "mail", quotes, concurrency)
        return {"mode": "in-process", **result}


def main() -> None:
    parser = argparse.ArgumentParser(description="K02 load test for the customer door")
    parser.add_argument("--quotes", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--url", help="Base URL of a running prototype; default runs in-process")
    parser.add_argument("--mail-dir", type=Path, help="Mail folder of the running prototype")
    args = parser.parse_args()
    if not 1 <= args.quotes <= 100_000 or not 1 <= args.concurrency <= 1_000:
        parser.error("Use 1 to 100000 quotes and 1 to 1000 parallel requests")
    result = asyncio.run(run(args.quotes, args.concurrency, args.url, args.mail_dir))
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["target_met"] else 1)


if __name__ == "__main__":
    main()
