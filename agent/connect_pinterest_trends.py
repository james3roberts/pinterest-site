#!/usr/bin/env python3
"""Connect JRC to Pinterest Trends with the read-only Client Credentials grant."""
from __future__ import annotations

import getpass
import os

from worker import get_pinterest_trends_access_token, load_env, persist_local_env
from verify_pinterest_connection import collect_live_report, main as verify_main


def main() -> int:
    load_env()
    print("JRC Market Hunter — Pinterest Trends connection")
    print("This uses Pinterest's read-only Client Credentials grant.")
    print("No browser callback or board/Pin publishing permission is needed.")

    client_id = os.getenv("PINTEREST_CLIENT_ID", "").strip()
    if not client_id:
        client_id = input("Pinterest app ID [1650580]: ").strip() or "1650580"

    client_secret = os.getenv("PINTEREST_CLIENT_SECRET", "").strip()
    if not client_secret:
        client_secret = getpass.getpass("Pinterest app secret (hidden): ").strip()
    if not client_id or not client_secret:
        print("App ID and app secret are required.")
        return 1

    persist_local_env({
        "PINTEREST_CLIENT_ID": client_id,
        "PINTEREST_CLIENT_SECRET": client_secret,
        "PINTEREST_ACCESS_TIER": os.getenv("PINTEREST_ACCESS_TIER", "trial").strip() or "trial",
    })

    try:
        get_pinterest_trends_access_token()
    except Exception as exc:
        print("Pinterest Trends authentication failed: " + str(exc)[:1000])
        return 1

    print("\nRead-only Trends token obtained. Running live endpoint checks now.\n")
    return verify_main()


if __name__ == "__main__":
    raise SystemExit(main())
