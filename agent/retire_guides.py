"""Unpublish templated guides, keeping any that a posted Pin links to. Nothing is deleted."""
from pathlib import Path

import worker


def main() -> None:
    worker.load_env()
    posted = worker.db_all("pinterest_pins",
        "select=article_id,destination_url&status=in.(published,manual_published)&order=id.asc", max_rows=10000)
    ids = {str(pin.get("article_id")) for pin in posted}
    slugs = {str(pin.get("destination_url") or "").rstrip("/").rsplit("/", 1)[-1] for pin in posted}
    guides = worker.db_all("articles",
        "select=id,slug&agent_generated=eq.true&status=eq.published&order=id.asc", max_rows=10000)
    old = [g for g in guides if str(g["id"]) not in ids and g["slug"] not in slugs]
    with (Path.home() / "JRC" / "unpublished-guides.txt").open("a") as log:
        log.write("".join(g["slug"] + "\n" for g in old))
    for guide in old:
        worker.db("articles", "PATCH", {"status": "draft"}, f"id=eq.{guide['id']}")
    print(f"Unpublished {len(old)} templated guides. Kept {len(guides) - len(old)} that posted Pins use.")


if __name__ == "__main__":
    main()
