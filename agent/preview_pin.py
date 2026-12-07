#!/usr/bin/env python3
"""Render a local Pin preview for visual review without uploading or touching Supabase."""
from __future__ import annotations

import argparse
from pathlib import Path

from worker import render_pin_png


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", default="7 Practical Work Gear Upgrades Worth Considering")
    parser.add_argument("--angle", default="WORK GEAR & TOOLS")
    parser.add_argument("--variant", type=int, default=0)
    parser.add_argument("--output", default=str(Path(__file__).resolve().parent / "pin-preview.png"))
    args = parser.parse_args()

    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(render_pin_png(args.title, args.angle, args.variant))
    print(f"Pin preview saved locally: {output}")
    print("This preview does not upload an image, create a Pin, or contact Supabase.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
