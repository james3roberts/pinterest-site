"""Re-check draft Pins that use Pixabay photos, then list the rising markets."""
import sys
import urllib.parse

import worker


def main() -> None:
    worker.load_env()
    pins = worker.db("pinterest_pins", "GET", None,
        "select=id,title,creative_angle,image_url,product_candidate_id,opportunity_id"
        "&agent_generated=eq.true&pin_type=eq.informational&status=eq.draft&limit=1000") or []
    checked = photos = failed = 0
    for index, pin in enumerate(pins):
        owner = pin.get("product_candidate_id") or pin.get("opportunity_id")
        if not owner:
            continue
        query = "select=alt_text&bucket=eq.jrc-pins&storage_path=eq." + urllib.parse.quote(f"{owner}/{pin['id']}.png", safe="")
        media = worker.db("media_assets", "GET", None, query)
        if not media or "(Pixabay;" not in str(media[0].get("alt_text")):
            continue
        try:
            worker.upload_pin_asset(str(owner), pin, index, allow_photo=True)
            after = worker.db("media_assets", "GET", None, query)
            checked += 1
            photos += str(after[0].get("alt_text")).startswith("Photo:")
        except Exception as exc:
            failed += 1
            print(f"Could not redo {pin['title']!r}: {exc}", file=sys.stderr)
    print(f"Photo Pins rechecked: {checked}. Still photos: {photos}. Back to artwork: {checked - photos}. Failed: {failed}.")

    rows = worker.db_all("agent_opportunities",
        "select=opportunity_title,score_explanation&status=in.(discovered,approved)&order=id.asc", max_rows=10000)
    rising = []
    for row in rows:
        change = (row.get("score_explanation") or {}).get("pinterest_category_outbound_click_mom_pct")
        if change and float(change) > 0:
            rising.append((float(change), row["opportunity_title"]))
    print(f"Rising shopping markets: {len(rising)}")
    for change, title in sorted(rising, reverse=True)[:15]:
        print(f"  +{change:g}%  {title}")


if __name__ == "__main__":
    main()
