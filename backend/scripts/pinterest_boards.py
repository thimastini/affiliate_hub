"""List your Pinterest boards, or create one, to get the PINTEREST_BOARD_ID the hub posts to.

Runs against the sandbox unless PINTEREST_SANDBOX=false. On the VPS:
    docker exec affiliate_hub-affiliate_hub-1 python -m scripts.pinterest_boards
    docker exec affiliate_hub-affiliate_hub-1 python -m scripts.pinterest_boards --create "Achadinhos"
"""

import argparse
import sys

import httpx

from app.config import get_settings
from app.publishers.pinterest import PRODUCTION, SANDBOX, unauthorized_reason


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--create", metavar="NAME", help="create a public board with this name")
    args = ap.parse_args()
    s = get_settings()
    if not s.pinterest_access_token:
        sys.exit("PINTEREST_ACCESS_TOKEN is not set in .env")
    base = SANDBOX if s.pinterest_sandbox else PRODUCTION
    client = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {s.pinterest_access_token}"}, timeout=30)
    print(f"Pinterest {'sandbox' if s.pinterest_sandbox else 'production'}")
    if args.create:
        r = client.post("/boards", json={"name": args.create, "privacy": "PUBLIC"})
        if r.status_code == 401:
            sys.exit(unauthorized_reason(r))
        r.raise_for_status()
        print(f"created {r.json()['name']!r}: PINTEREST_BOARD_ID={r.json()['id']}")
        return
    bookmark, seen = None, 0
    for _ in range(20):  # the sandbox can return empty pages with a bookmark, so keep paging
        params = {"page_size": 250, **({"bookmark": bookmark} if bookmark else {})}
        r = client.get("/boards", params=params)
        if r.status_code == 401:
            sys.exit(unauthorized_reason(r))
        r.raise_for_status()
        data = r.json()
        for b in data.get("items", []):
            seen += 1
            print(f"{b['id']}  {b['name']}")
        bookmark = data.get("bookmark")
        if not bookmark:
            break
    if not seen:
        print('no boards yet: run with --create "Achadinhos"')


if __name__ == "__main__":
    main()
