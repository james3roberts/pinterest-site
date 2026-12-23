"""Publish the focus guides and point matching draft Pins at them."""
import urllib.parse

import worker
from featured_guides import GUIDES, guide_for


def main() -> None:
    worker.load_env()
    for guide in GUIDES:
        row = {"title": guide["title"], "excerpt": guide["excerpt"], "content": guide["content"],
               "status": "published", "seo_title": guide["title"][:60],
               "seo_description": guide["excerpt"][:160]}
        slug = urllib.parse.quote(guide["slug"])
        if worker.db("articles", "GET", None, f"select=id&slug=eq.{slug}"):
            worker.db("articles", "PATCH", row, f"slug=eq.{slug}")
        else:
            worker.db("articles", "POST", {**row, "slug": guide["slug"], "published_at": worker.now(),
                                           "agent_generated": False})
        print(worker.jrc_guide_url(guide["slug"]))

    moved = 0
    pins = worker.db("pinterest_pins", "GET", None,
        "select=id,title&status=eq.draft&agent_generated=eq.true&pin_type=eq.informational&limit=1000") or []
    for pin in pins:
        guide = guide_for(pin["title"])
        if guide:
            worker.db("pinterest_pins", "PATCH", {"destination_url": worker.jrc_guide_url(guide["slug"])},
                      f"id=eq.{pin['id']}&status=eq.draft")
            moved += 1
    print(f"Draft Pins now linked to these guides: {moved}")


if __name__ == "__main__":
    main()
