"""Clear old unapproved Pins after you type yes."""
import worker


def main() -> None:
    worker.load_env()
    old = worker.db_all("pinterest_pins", "select=id&status=eq.draft&order=id.asc", max_rows=10000)
    print(f"Old unapproved Pins in the queue: {len(old)}")
    if old and input("Type yes to clear them: ").strip().lower() == "yes":
        for pin in old:
            worker.db("pinterest_pins", "PATCH", {"status": "rejected"}, f"id=eq.{pin['id']}&status=eq.draft")
        print("Cleared.")


if __name__ == "__main__":
    main()
