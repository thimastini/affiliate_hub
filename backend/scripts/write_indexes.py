"""Write firestore.indexes.json from the queries the store declares (app.store.base.INDEXES).

Run after adding a composite query: python -m scripts.write_indexes
Then deploy with: firebase deploy --only firestore --project fid-affiliate-hub
"""

import json
from pathlib import Path

import app.store  # noqa: F401  (each store module registers its queries on import)
from app.store.base import INDEXES

OUT = Path(__file__).resolve().parents[2] / "firestore.indexes.json"


def main() -> None:
    indexes = [
        {"collectionGroup": col, "queryScope": "COLLECTION",
         "fields": [{"fieldPath": f, "order": o} for f, o in fields]}
        for col, fields in dict.fromkeys(INDEXES)
    ]
    OUT.write_text(json.dumps({"indexes": indexes, "fieldOverrides": []}, indent=2) + "\n", encoding="utf-8")
    print(f"{len(indexes)} indexes written to {OUT}")


if __name__ == "__main__":
    main()
