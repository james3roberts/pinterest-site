#!/usr/bin/env python3
"""Connect JRC to Pinterest locally and store OAuth credentials in agent/.env."""
from __future__ import annotations

import getpass
import hmac
import os
import secrets
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from pinterest_publisher import exchange_authorization_code

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"
DEFAULT_REDIRECT = "http://localhost:8765/callback"
SCOPES = "user_accounts:read,boards:read,boards:write,pins:read,pins:write"


def load_existing_env() -> None:
    """Reuse existing local app credentials when reauthorizing additional OAuth scopes."""
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def save_env(values: dict[str, str]) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    pending = dict(values)
    output = []
    for line in lines:
        key, separator, _value = line.partition("=")
        if separator and key.strip() in pending:
            name = key.strip()
            output.append(f"{name}={pending.pop(name)}")
        else:
            output.append(line)
    output.extend(f"{key}={value}" for key, value in pending.items())
    temp = ENV_FILE.with_name(ENV_FILE.name + ".tmp")
    temp.write_text("\n".join(output) + "\n", encoding="utf-8")
    os.chmod(temp, 0o600)
    os.replace(temp, ENV_FILE)
    os.chmod(ENV_FILE, 0o600)


def main() -> int:
    load_existing_env()
    print("JRC Pinterest connection")
    print("Register this exact redirect URI in your Pinterest developer app:")
    print(f"  {DEFAULT_REDIRECT}")
    environment = (input("Pinterest environment [production for live Trends data; sandbox for isolated publishing tests, default production]: ").strip().casefold() or "production")
    if environment not in {"sandbox", "production"}:
        raise SystemExit("Choose either sandbox or production.")
    os.environ["PINTEREST_ENVIRONMENT"] = environment
    access_tier = (input("Pinterest access tier [trial/standard, default trial; choose standard only after approval]: ").strip().casefold() or "trial")
    if access_tier not in {"trial", "standard"}:
        raise SystemExit("PINTEREST_ACCESS_TIER must be trial or standard.")
    client_id = os.getenv("PINTEREST_CLIENT_ID", "").strip() or input("Pinterest app ID: ").strip()
    client_secret = os.getenv("PINTEREST_CLIENT_SECRET", "").strip() or getpass.getpass("Pinterest app secret (hidden): ").strip()
    if not client_id or not client_secret:
        raise SystemExit("Pinterest app ID and app secret are required.")
    redirect_uri = input(f"Redirect URI [{DEFAULT_REDIRECT}]: ").strip() or DEFAULT_REDIRECT
    parsed_redirect = urllib.parse.urlparse(redirect_uri)
    if parsed_redirect.scheme != "http" or parsed_redirect.hostname not in ("localhost", "127.0.0.1"):
        raise SystemExit("For this local helper, the redirect URI must use http://localhost or http://127.0.0.1.")
    if parsed_redirect.path != "/callback" or parsed_redirect.query or parsed_redirect.fragment:
        raise SystemExit("The local redirect URI path must be exactly /callback, with no query or fragment.")
    port = parsed_redirect.port or 80
    callback_host = parsed_redirect.hostname
    state = secrets.token_urlsafe(32)
    params = urllib.parse.urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPES,
        "state": state,
    })
    authorization_url = "https://www.pinterest.com/oauth/?" + params

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            if parsed.path != "/callback":
                self.send_error(404)
                return
            received_state = (query.get("state") or [""])[0]
            if not hmac.compare_digest(received_state, state):
                self.server.oauth_error = "OAuth state did not match; connection cancelled."
                self.send_error(400, "OAuth state mismatch")
                return
            if query.get("error"):
                self.server.oauth_error = (query.get("error_description") or query["error"])[0]
                self.send_error(400, "Pinterest authorization was not completed")
                return
            self.server.authorization_code = (query.get("code") or [""])[0]
            body = b"Pinterest authorization received. You can close this tab and return to the terminal."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = HTTPServer(("127.0.0.1", port), CallbackHandler)
    server.timeout = 300
    print("\nOpening Pinterest authorization. Approve the requested board and Pin permissions.")
    print("If your browser does not open, copy this URL into it:\n" + authorization_url)
    webbrowser.open(authorization_url)
    try:
        server.handle_request()
    finally:
        server.server_close()

    if getattr(server, "oauth_error", None):
        raise SystemExit("Pinterest connection was not completed: " + server.oauth_error)
    code = getattr(server, "authorization_code", "")
    if not code:
        raise SystemExit("No authorization response was received within five minutes.")

    tokens = exchange_authorization_code(
        client_id=client_id,
        client_secret=client_secret,
        code=code,
        redirect_uri=redirect_uri,
    )
    values = {
        "PINTEREST_ENVIRONMENT": environment,
        "PINTEREST_ACCESS_TIER": access_tier,
        "PINTEREST_CLIENT_ID": client_id,
        "PINTEREST_CLIENT_SECRET": client_secret,
        "PINTEREST_ACCESS_TOKEN": str(tokens["access_token"]),
        "PINTEREST_REFRESH_TOKEN": str(tokens["refresh_token"]),
        "PINTEREST_ACCESS_TOKEN_EXPIRES_AT": str(tokens["access_token_expires_at"]),
        "PINTEREST_GRANTED_SCOPES": str(tokens.get("scope") or ""),
    }
    if tokens.get("refresh_token_expires_at"):
        values["PINTEREST_REFRESH_TOKEN_EXPIRES_AT"] = str(tokens["refresh_token_expires_at"])
    save_env(values)
    print("\nPinterest OAuth connection saved locally.")
    print("Environment: " + environment + (" (isolated test account/data)" if environment == "sandbox" else " (production API endpoint)"))
    print("Access tier: " + access_tier + (" (creator-only Pins until Standard access is approved)" if access_tier == "trial" else " (set only after Pinterest confirms Standard access)"))
    print("Granted scopes: " + str(tokens.get("scope") or "verified by the authorization response"))
    print("Secrets were not printed. The .env file is restricted to your Ubuntu user (mode 0600).")
    print("Run the JRC worker update/validation script after applying the database migrations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
