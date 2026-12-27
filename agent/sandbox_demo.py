"""Demo for Pinterest's review: log in with OAuth, then create a board and Pin in the sandbox.

Saves nothing: no tokens, settings or database rows are changed. Never prints secrets.
"""
import hmac
import os
import secrets
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import worker
from pinterest_publisher import create_image_pin, exchange_authorization_code, find_or_create_board

REDIRECT = "http://localhost:8765/callback"
SCOPES = "user_accounts:read,boards:read,boards:write,pins:read,pins:write"


def authorize(client_id: str) -> str:
    state = secrets.token_urlsafe(24)
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(url.query)
            if url.path == "/callback" and hmac.compare_digest((query.get("state") or [""])[0], state):
                result["code"] = (query.get("code") or [""])[0]
            self.send_response(200 if result.get("code") else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Authorized. Return to JRC." if result.get("code") else b"Not authorized.")

        def log_message(self, *_args):
            return

    address = "https://www.pinterest.com/oauth/?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": SCOPES, "state": state})
    server = HTTPServer(("127.0.0.1", 8765), Callback)
    server.timeout = 300
    print("Opening Pinterest so you can grant access...\n" + address)
    webbrowser.open(address)
    try:
        server.handle_request()
    finally:
        server.server_close()
    if not result.get("code"):
        raise SystemExit("Pinterest did not authorize the app.")
    return result["code"]


def main() -> None:
    worker.load_env()
    os.environ["PINTEREST_ENVIRONMENT"] = "sandbox"
    client_id = os.environ["PINTEREST_CLIENT_ID"]
    pins = worker.db("pinterest_pins", "GET", None,
                     "select=title,image_url&image_url=not.is.null&order=created_at.desc&limit=1")
    if not pins:
        raise SystemExit("No Pin image found to use.")

    input("\nJRC publishing demo. Start recording, then press Enter. ")
    code = authorize(client_id)
    tokens = exchange_authorization_code(client_id=client_id, client_secret=os.environ["PINTEREST_CLIENT_SECRET"],
                                         code=code, redirect_uri=REDIRECT)
    print("OAuth access token received.")

    input("\nPress Enter to create the board. ")
    board = find_or_create_board(access_token=tokens["access_token"], board_name="JRC Buying Guides")
    print("Board ready: " + str(board.get("name", "JRC Buying Guides")))

    input("\nPress Enter to publish the Pin. ")
    print("Image: " + pins[0]["image_url"])
    created = create_image_pin(
        access_token=tokens["access_token"], board_id=board["id"], title=pins[0]["title"][:100],
        description="Sandbox demonstration of JRC publishing a Pin.", image_url=pins[0]["image_url"],
        link="https://jrc-pin-site.netlify.app/guides/how-to-choose-sunglasses")
    address = f"https://www.pinterest.com/pin/{created['id']}/"
    print("Pin created: " + address)
    webbrowser.open(address)


if __name__ == "__main__":
    main()
