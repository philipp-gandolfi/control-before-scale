"""The subscription keeper (C5; Design 2A.3 and 5.9): every registered mailbox has one live subscription.

It runs with the delta timer and on a lifecycle wake-up:
- it lists this application's subscriptions; one whose resource is not a registered mailbox's inbox is reported
  (`subscription.outside_allowlist`), never removed. If one of them carries V2's own notification URL, the keeper
  creates nothing in that run: a resource it cannot read must not make it subscribe again every five minutes;
- a registered mailbox without a subscription gets one; one whose newest subscription ends within the renewal margin
  is renewed;
- `reauthorizationRequired` is answered with one PATCH of the expiry, which renews and reauthorizes; V2 never posts
  `/reauthorize`, which Microsoft says not to combine with a PATCH within ten minutes (EM17 G-F66).
  `subscriptionRemoved` runs the keeper's rules, which create the subscription again;
- the notification URL carries the generation of the clientState secret (`?v=` and eight hex characters of its hash).
  After a rotation the keeper renews no subscription of an earlier generation: it shortens each to end within an hour
  (`RETIRE`) and creates the new one once Graph accepts it. Graph documents a 409 for a second subscription of the
  same resource and change type, so a 409 while the old one lives is waiting, not a failure; a 409 without an old one
  is `subscription.conflict` (EM18-17). The webhook accepts the previous secret meanwhile (settings);
- a failed create or renewal alarms (`subscription.renew_failed`): the delta timer keeps the mailbox read meanwhile,
  and the next run tries again. A failed shortening is `subscription.retire_failed`: the old one still runs out.
"""

import datetime as dt
import hashlib
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from emh.inbound.ports import CaptureError, ConflictError
from emh.obs.metrics import Metrics
from emh.ports.effects import Alarms
from emh.ports.queue import WakeReason

INBOX = re.compile(
    r"/?users(?:/(?P<path>[0-9a-f-]{36})|\('(?P<key>[0-9a-f-]{36})'\))(?:@[0-9a-f-]{36})?/mailFolders\('inbox'\)/messages",
    re.IGNORECASE,
)
RETIRE = dt.timedelta(hours=1)  # an earlier generation's subscription ends within this; Graph's minimum is 45 minutes
RETIRE_MARGIN = dt.timedelta(minutes=10)  # so a shortened one is not shortened again


class Subscribed(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def resource(self) -> str: ...

    @property
    def expires(self) -> dt.datetime: ...

    @property
    def lifecycle(self) -> bool: ...

    @property
    def notification_url(self) -> str: ...


class SubscriptionApi(Protocol):
    def subscriptions(self) -> Sequence[Subscribed]: ...

    def create(
        self,
        *,
        mailbox_id: str,
        notification_url: str,
        lifecycle_url: str,
        client_state: str,
        expires: dt.datetime,
        at: dt.datetime,
    ) -> Subscribed: ...

    def renew(self, subscription_id: str, expires: dt.datetime, at: dt.datetime) -> Subscribed: ...


@dataclass(frozen=True, slots=True)
class KeeperSettings:
    mailboxes: Mapping[str, str]  # business code -> directory object ID, lowercase
    notification_url: str
    lifecycle_url: str
    client_state: Callable[[str], str]  # mailbox -> its clientState
    lifetime: dt.timedelta = dt.timedelta(days=3)
    renew_within: dt.timedelta = dt.timedelta(hours=36)


@dataclass(slots=True)
class KeepReport:
    created: list[str] = field(default_factory=list)
    renewed: list[str] = field(default_factory=list)
    reauthorized: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    retired: list[str] = field(default_factory=list)  # an earlier generation's subscription, shortened to end soon
    waiting: list[str] = field(default_factory=list)  # Graph refused the new one (409) or the keeper held back
    outside: int = 0
    unattributed: int = 0  # V2's own URL on a resource the keeper cannot attribute: no create in this run
    stale: int = 0  # subscriptions of an earlier clientState secret: never renewed, shortened, then they run out


@dataclass(slots=True)
class Keeper:
    api: SubscriptionApi
    settings: KeeperSettings
    alarms: Alarms
    metrics: Metrics

    def keep(self, at: dt.datetime) -> KeepReport:
        report = KeepReport()
        try:
            live = self.api.subscriptions()
        except CaptureError:
            report.failed += sorted(self.settings.mailboxes)
            for failed in report.failed:
                self.alarms.alarm("subscription.renew_failed", failed)
            return report
        return self._keep(live, at, report)

    def _keep(self, live: Sequence[Subscribed], at: dt.datetime, report: KeepReport) -> KeepReport:
        owner = {v: k for k, v in self.settings.mailboxes.items()}
        newest: dict[str, Subscribed] = {}
        earlier: dict[str, list[Subscribed]] = {}
        for sub in live:
            found = INBOX.fullmatch(sub.resource)
            mailbox = owner.get((found.group("path") or found.group("key")).lower()) if found else None
            if mailbox is None or not sub.lifecycle:
                report.outside += 1
                if sub.notification_url == self.settings.notification_url:
                    report.unattributed += 1
                self.alarms.alarm("subscription.outside_allowlist", hashlib.sha256(sub.id.encode()).hexdigest())
                continue
            if sub.notification_url != self.settings.notification_url:
                earlier.setdefault(mailbox, []).append(sub)
                continue
            if mailbox not in newest or sub.expires > newest[mailbox].expires:
                newest[mailbox] = sub
        for code, subs in sorted(earlier.items()):
            for sub in sorted(subs, key=lambda s: s.id):
                report.stale += 1
                if sub.expires - at > RETIRE + RETIRE_MARGIN:
                    self._retire(code, sub, at, report)
        for code in sorted(self.settings.mailboxes):
            current = newest.get(code)
            if current is None:
                if report.unattributed:
                    report.waiting.append(code)
                else:
                    self._create(code, at, report, earlier=code in earlier)
            elif current.expires - at <= self.settings.renew_within:
                self._renew(code, current, at, report)
            else:
                self.metrics.record("emh.subscription.lifetime_s", (current.expires - at).total_seconds(), mailbox=code)
        return report

    def lifecycle(self, mailbox: str, reason: WakeReason, subscription: str, at: dt.datetime) -> KeepReport:
        """A lifecycle wake-up for one mailbox; `missed` needs only the delta run that follows."""
        report = KeepReport()
        if mailbox not in self.settings.mailboxes or reason is WakeReason.MISSED:
            return report
        try:
            live = self.api.subscriptions()
        except CaptureError:
            self._fail(mailbox, report)
            return report
        if reason is WakeReason.REAUTHORIZE:
            sub = next((s for s in live if s.id == subscription), None)
            if sub is not None and sub.notification_url == self.settings.notification_url:
                if self._renew(mailbox, sub, at, report):  # one PATCH renews and reauthorizes
                    report.reauthorized.append(mailbox)
                return report
        return self._keep(live, at, report)  # removed, gone, or an earlier generation's: the keeper's rules decide

    def _create(self, code: str, at: dt.datetime, report: KeepReport, *, earlier: bool) -> None:
        try:
            sub = self.api.create(
                mailbox_id=self.settings.mailboxes[code],
                notification_url=self.settings.notification_url,
                lifecycle_url=self.settings.lifecycle_url,
                client_state=self.settings.client_state(code),
                expires=at + self.settings.lifetime,
                at=at,
            )
        except ConflictError:
            report.waiting.append(code)
            if not earlier:  # no earlier generation explains the 409: another subscription of this app is hidden
                self.alarms.alarm("subscription.conflict", code)
            return
        except CaptureError:
            self._fail(code, report)
            return
        report.created.append(code)
        self.metrics.record("emh.subscription.lifetime_s", (sub.expires - at).total_seconds(), mailbox=code)

    def _renew(self, code: str, sub: Subscribed, at: dt.datetime, report: KeepReport) -> bool:
        try:
            renewed = self.api.renew(sub.id, at + self.settings.lifetime, at)
        except CaptureError:
            self._fail(code, report)
            return False
        report.renewed.append(code)
        self.metrics.record("emh.subscription.lifetime_s", (renewed.expires - at).total_seconds(), mailbox=code)
        return True

    def _retire(self, code: str, sub: Subscribed, at: dt.datetime, report: KeepReport) -> None:
        try:
            self.api.renew(sub.id, at + RETIRE, at)
        except CaptureError:
            self.alarms.alarm("subscription.retire_failed", code)
            return
        report.retired.append(code)

    def _fail(self, code: str, report: KeepReport) -> None:
        report.failed.append(code)
        self.alarms.alarm("subscription.renew_failed", code)
