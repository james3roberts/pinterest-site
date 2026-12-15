#!/usr/bin/env python3
"""Verify Supabase Storage can upload, read, and delete a temporary probe object.

The probe contains no user data and is deleted immediately. This is a write test,
unlike preflight.py, which intentionally remains read-only.
"""
from __future__ import annotations

import os
import sys
import urllib.parse
import urllib.request
import uuid


def storage_round_trip(base_url: str, key: str, opener=urllib.request.urlopen) -> str:
    base = base_url.rstrip("/")
    path = f".healthcheck/market-hunter-{uuid.uuid4().hex}.txt"
    encoded_path = urllib.parse.quote(path, safe="/")
    object_url = f"{base}/storage/v1/object/jrc-pins/{encoded_path}"
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"

    payload = b"JRC Market Hunter temporary storage check.\n"
    uploaded = False
    try:
        upload = urllib.request.Request(
            object_url,
            data=payload,
            headers={**headers, "Content-Type": "text/plain", "x-upsert": "false"},
            method="POST",
        )
        with opener(upload, timeout=20) as response:
            response.read()
        uploaded = True

        public_url = f"{base}/storage/v1/object/public/jrc-pins/{encoded_path}"
        public_request = urllib.request.Request(public_url, method="GET")
        with opener(public_request, timeout=20) as response:
            public_actual = response.read()
        if public_actual != payload:
            raise RuntimeError("Storage probe public read-back did not match the uploaded bytes.")

        read_url = f"{base}/storage/v1/object/authenticated/jrc-pins/{encoded_path}"
        read_request = urllib.request.Request(read_url, headers=headers, method="GET")
        with opener(read_request, timeout=20) as response:
            actual = response.read()
        if actual != payload:
            raise RuntimeError("Storage probe authenticated read-back did not match the uploaded bytes.")

        delete = urllib.request.Request(object_url, headers=headers, method="DELETE")
        with opener(delete, timeout=20) as response:
            response.read()
        uploaded = False
        return path
    finally:
        if uploaded:
            # Best-effort cleanup if the read-back or another step fails.
            cleanup = urllib.request.Request(object_url, headers=headers, method="DELETE")
            try:
                with opener(cleanup, timeout=20) as response:
                    response.read()
            except Exception:
                print("WARNING: temporary Storage probe could not be deleted: " + path, file=sys.stderr)


def main() -> int:
    from worker import load_env

    load_env()
    base = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base.startswith("https://") or not key:
        print("FAIL: SUPABASE_URL and a server-side Supabase key are required.")
        return 1
    try:
        path = storage_round_trip(base, key)
    except Exception as exc:
        print(f"FAIL: Supabase Storage upload/read/delete check failed: {type(exc).__name__}: {str(exc)[:500]}")
        return 1
    print("PASS: Supabase Storage upload, public read, authenticated read-back, and delete succeeded.")
    print("Temporary probe removed: " + path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
