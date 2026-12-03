"""Sign-in for the setup run (rule S4, decision E1).

Default: authorization code with PKCE through a browser and a loopback address on this PC.
Fallback: device code, only with --device-code, because Microsoft recommends blocking it.
Tokens live in memory only. The sign-in code and every token stay out of the log (rule S5).
Standard library only (decision E3).
"""
from __future__ import annotations

import base64
import errno
import hashlib
import http.server
import json
import os
import secrets
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from typing import Any

from control_tower.errors import Stop
from control_tower.setup.log import Out

USER_AGENT = "NONISV|GandolfiInsight|ControlTowerSetup/4.0"
# The sign-in service. Only the tests point it elsewhere, at a local stand-in.
AUTHORITY = os.environ.get("CT_SETUP_AUTHORITY", "https://login.microsoftonline.com").rstrip("/")
# How the sign-in page is opened. "fetch" is for the tests only.
BROWSER = os.environ.get("CT_SETUP_BROWSER", "system")
WAIT_SECONDS = 300

HINTS = (
    ("AADSTS7000218", "Register http://localhost under Mobile and desktop applications, not under Web. With --device-code,"
                      " also turn on 'Allow public client flows' (BK09, step 1)."),
    ("AADSTS65001", "An admin must grant consent to the app's SharePoint permission (BK09, step 1)."),
    ("AADSTS700016", "The app registration was not found. Check --client-id and --tenant."),
    ("AADSTS90002", "The tenant was not found. Check --tenant."),
    ("AADSTS50020", "Sign in with a member account of Kinward Freight's tenant, not a guest."),
    ("AADSTS50011", "Add the redirect address http://localhost under Mobile and desktop applications (BK09, step 1)."),
    ("AADSTS53003", "Conditional Access blocked this sign-in. Ask IT which sign-in this PC may use."),
)


def hint(answer: dict[str, Any]) -> str:
    text = str(answer.get("error_description") or answer.get("error") or answer)
    first = text.splitlines()[0]
    return next((f"{first} {advice}" for code, advice in HINTS if code in text), first)


class SignIn:
    """Holds the token in memory and renews it with the refresh token."""

    def __init__(self, tenant: str, client_id: str, resource: str, out: Out) -> None:
        self.base = f"{AUTHORITY}/{urllib.parse.quote(tenant)}/oauth2/v2.0"
        self.client_id = client_id
        self.scope = f"{resource}/.default offline_access"
        self.out = out
        self.access: str | None = None
        self.refresh_token: str | None = None
        self.expires = 0.0

    def post(self, url: str, form: dict[str, str]) -> tuple[int, dict[str, Any]]:
        data = urllib.parse.urlencode(form).encode()
        req = urllib.request.Request(url, data=data, method="POST", headers={
            "Content-Type": "application/x-www-form-urlencoded", "User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {"error": f"HTTP {e.code}"}
        except (urllib.error.URLError, OSError) as e:
            raise Stop(f"The sign-in service did not answer: {e}. Check the network or the proxy.") from e

    def keep(self, tokens: dict[str, Any]) -> None:
        self.access = tokens["access_token"]
        self.refresh_token = tokens.get("refresh_token", self.refresh_token)
        self.expires = time.time() + int(tokens.get("expires_in", 3600))

    def refresh(self) -> bool:
        if not self.refresh_token:
            return False
        status, tokens = self.post(self.base + "/token", {
            "grant_type": "refresh_token", "client_id": self.client_id,
            "refresh_token": self.refresh_token, "scope": self.scope})
        if status == 200 and "access_token" in tokens:
            self.keep(tokens)
            return True
        return False

    def token(self) -> str:
        if time.time() > self.expires - 300:
            self.refresh()
        return self.access or ""

    def start(self) -> None:
        raise NotImplementedError


class _Catcher(http.server.BaseHTTPRequestHandler):
    """Receives the one redirect from the sign-in page on the loopback address."""

    result: dict[str, str] = {}
    done = threading.Event()

    def do_GET(self) -> None:  # noqa: N802 (name fixed by http.server)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        if "code" not in query and "error" not in query:
            self.send_response(404)
            self.end_headers()
            return
        type(self).result = {k: v[0] for k, v in query.items()}
        body = b"<html><body><p>Signed in. You can close this window and return to the setup.</p></body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        type(self).done.set()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 (signature fixed by http.server)
        pass


class _Server6(http.server.HTTPServer):
    address_family = socket.AF_INET6


def _loopback_servers() -> list[http.server.HTTPServer]:
    """One port on both loopback addresses. The redirect address says `localhost`, which a browser may
    resolve to ::1 or to 127.0.0.1 (CT10 finding 5). Without IPv6 on this PC, 127.0.0.1 alone."""
    for _ in range(5):
        v4 = http.server.HTTPServer(("127.0.0.1", 0), _Catcher)
        try:
            return [v4, _Server6(("::1", v4.server_address[1]), _Catcher)]
        except OSError as e:
            if e.errno != errno.EADDRINUSE:      # no IPv6 here: the IPv4 listener is enough
                return [v4]
            v4.server_close()                    # the port is taken on ::1: try another pair
    return [http.server.HTTPServer(("127.0.0.1", 0), _Catcher)]


class PkceSignIn(SignIn):
    def start(self) -> None:
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(16)
        _Catcher.result = {}
        _Catcher.done = threading.Event()
        servers = _loopback_servers()
        redirect = f"http://localhost:{servers[0].server_address[1]}"
        url = self.base + "/authorize?" + urllib.parse.urlencode({
            "client_id": self.client_id, "response_type": "code", "redirect_uri": redirect,
            "response_mode": "query", "scope": self.scope, "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256", "prompt": "select_account"})
        self.out.screen_only("A browser window opens for the sign-in. Sign in as the Control Tower Lead.\n"
                             f"If no window opens, copy this address into a browser:\n{url}",
                             "Sign-in: browser window opened (address shown on screen only).")
        if BROWSER == "fetch":   # tests: follow the redirect without a browser
            threading.Thread(target=lambda: urllib.request.urlopen(url, timeout=30).read(), daemon=True).start()
        else:
            webbrowser.open(url)
        for server in servers:
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
        try:
            _Catcher.done.wait(WAIT_SECONDS)
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
        got = _Catcher.result
        if not got:
            raise Stop("No sign-in arrived within five minutes. Run the script again.")
        if got.get("state") != state:
            raise Stop("The sign-in answer did not match this run. Run the script again.")
        if "error" in got:
            raise Stop("Sign-in failed. " + hint(got))
        status, tokens = self.post(self.base + "/token", {
            "grant_type": "authorization_code", "client_id": self.client_id, "code": got["code"],
            "redirect_uri": redirect, "code_verifier": verifier, "scope": self.scope})
        if status != 200 or "access_token" not in tokens:
            raise Stop("Sign-in failed. " + hint(tokens))
        self.keep(tokens)


class DeviceCodeSignIn(SignIn):
    def start(self) -> None:
        status, js = self.post(self.base + "/devicecode", {"client_id": self.client_id, "scope": self.scope})
        if status != 200 or "device_code" not in js:
            raise Stop("Sign-in could not start. " + hint(js))
        message = js.get("message") or f"Open {js['verification_uri']} and enter the code {js['user_code']}."
        self.out.screen_only(message, "Sign-in: device code shown on screen only.")
        interval = int(js.get("interval", 5))
        deadline = time.time() + int(js.get("expires_in", 900))
        while time.time() < deadline:
            time.sleep(interval)
            status, tokens = self.post(self.base + "/token", {
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": self.client_id, "device_code": js["device_code"]})
            if status == 200 and "access_token" in tokens:
                self.keep(tokens)
                return
            error = tokens.get("error")
            if error == "authorization_pending":
                continue
            if error == "slow_down":
                interval += 5
                continue
            raise Stop("Sign-in failed. " + hint(tokens))
        raise Stop("The sign-in code expired. Run the script again and enter the code within 15 minutes.")
