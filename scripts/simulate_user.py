#!/usr/bin/env python3
"""Generate or optionally ingest a labeled 14-day Axersa synthetic dataset."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

from axersa.simulator import generate_dataset


def post_json(base_url: str, path: str, payload: dict) -> None:
    request = Request(
        base_url.rstrip("/") + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=15) as response:
        if response.status >= 300:
            raise RuntimeError(f"{path} returned HTTP {response.status}")
        response.read()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=14, help="number of synthetic days (1-90)")
    parser.add_argument("--subject-id", default="demo-axersa-user")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--output", type=Path, default=Path("axersa-14-day-synthetic.json"))
    parser.add_argument(
        "--ingest",
        action="store_true",
        help="POST generated records to a running local Axersa instance",
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    args = parser.parse_args()

    dataset = generate_dataset(subject_id=args.subject_id, days=args.days, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")

    if args.ingest:
        total = 0
        for item in dataset["glucose_readings"]:
            post_json(args.base_url, "/api/metabolic/glucose", item)
            total += 1
        for item in dataset["biometric_summaries"]:
            post_json(args.base_url, "/api/metabolic/biometrics", item)
            total += 1
        for item in dataset["ambient_events"]:
            post_json(args.base_url, "/api/ambient/events", item)
            total += 1
        print(f"Ingested {total} SYNTHETIC records into {args.base_url}.")
    else:
        print(
            f"Wrote {len(dataset['glucose_readings'])} glucose, "
            f"{len(dataset['biometric_summaries'])} biometric, and "
            f"{len(dataset['ambient_events'])} ambient SYNTHETIC records to {args.output}."
        )
        print("No network requests were made. Data is synthetic, not field or patient data.")


if __name__ == "__main__":
    main()
