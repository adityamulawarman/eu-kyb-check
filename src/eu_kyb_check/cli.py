"""CLI entry point for offline EU/UK checksum checks and Apify cloud KYB lookups."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from dataclasses import asdict
from typing import Any

from eu_kyb_check.validators import check_identifier

ACTOR_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "aditya.mulawarman~eu-uk-company-registry-kyb/run-sync-get-dataset-items"
)


def call_apify_actor(payload: dict[str, Any], token: str, timeout: float = 60.0) -> Any:
    """Invoke the official Apify Actor synchronously using stdlib urllib."""
    req = urllib.request.Request(
        ACTOR_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return json.loads(resp.read().decode("utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eu-kyb-check",
        description=(
            "Free offline EU/UK company & VAT checksum validator (SIREN, SIRET, Brreg, "
            "ARES IČO, LEI, UK CRN, EU VAT). Add --lookup or --new-companies to fetch live "
            "official registry data via Apify."
        ),
    )
    parser.add_argument(
        "identifiers",
        nargs="*",
        help="One or more registration numbers, LEIs, or EU VAT numbers to validate.",
    )
    parser.add_argument(
        "--country",
        help="Optional ISO-2 country hint (e.g. FR, NO, CZ, GB) to disambiguate 8/9-digit IDs.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output machine-readable JSON.",
    )
    parser.add_argument(
        "--lookup",
        action="store_true",
        help="Run live KYB lookup via Apify Actor (requires APIFY_TOKEN).",
    )
    parser.add_argument(
        "--new-companies",
        action="store_true",
        help="Fetch daily newly incorporated EU/UK companies via Apify Actor (requires APIFY_TOKEN).",
    )
    parser.add_argument(
        "--countries",
        nargs="+",
        default=["FR", "NO", "CZ", "GB"],
        help="Country codes for --new-companies or --lookup (default: FR NO CZ GB).",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Look-back window in days for --new-companies (default: 7).",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=10,
        help="Max records returned by cloud commands (default: 10).",
    )
    parser.add_argument(
        "--token",
        help="Apify API token (defaults to APIFY_TOKEN environment variable).",
    )
    return parser


def _require_token(cli_token: str | None) -> str:
    token = (cli_token or os.environ.get("APIFY_TOKEN") or "").strip()
    if not token:
        print(
            "Error: APIFY_TOKEN is required for cloud lookups.\n"
            "Get a free token ($5/mo credits ≈ 3,300 KYB records) at:\n"
            "  https://console.apify.com/settings/integrations\n"
            "Or run offline checksum validation without --lookup / --new-companies.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return token


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.new_companies:
        token = _require_token(args.token)
        payload = {
            "mode": "new_incorporations",
            "countries": [c.upper() for c in args.countries],
            "incorporatedWithinDays": args.days,
            "maxItems": args.max_items,
        }
        try:
            items = call_apify_actor(payload, token)
        except urllib.error.HTTPError as exc:
            print(f"Apify API error: HTTP {exc.code}", file=sys.stderr)
            return 1
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return 0

    if not args.identifiers:
        build_parser().print_help()
        return 2

    checks = [check_identifier(raw, country_hint=args.country) for raw in args.identifiers]

    if args.lookup:
        token = _require_token(args.token)
        valid_ids = [c.normalized for c in checks if c.valid]
        invalid = [c for c in checks if not c.valid]
        if invalid and not valid_ids:
            print(json.dumps([asdict(c) for c in invalid], indent=2, ensure_ascii=False))
            return 1
        payload = {
            "mode": "lookup",
            "queries": valid_ids,
            "countries": [c.upper() for c in args.countries],
            "maxItems": args.max_items,
        }
        try:
            items = call_apify_actor(payload, token)
        except urllib.error.HTTPError as exc:
            print(f"Apify API error: HTTP {exc.code}", file=sys.stderr)
            return 1
        if invalid:
            items = [
                *items,
                *[
                    {
                        "status": "INVALID_CHECKSUM",
                        "checksumValid": False,
                        "queryInput": c.input,
                        "reason": c.reason,
                    }
                    for c in invalid
                ],
            ]
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return 0

    if args.as_json:
        print(json.dumps([asdict(c) for c in checks], indent=2, ensure_ascii=False))
    else:
        for c in checks:
            mark = "PASS" if c.valid else "FAIL"
            detail = f" ({c.reason})" if c.reason else ""
            print(f"[{mark}] {c.input} -> kind={c.kind} country={c.country or '-'}{detail}")

    return 0 if all(c.valid for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
