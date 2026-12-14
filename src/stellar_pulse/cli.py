"""CLI: stellar-pulse <account> [more accounts...] [--network testnet|mainnet]
        [--json] [--html FILE]

Exit codes: 0 ok, 1 usage/invalid address, 2 account not found / Horizon error.
The --json output is the agent interface: stable keys, prioritised
recommendations, no prose to parse.
"""
from __future__ import annotations
import argparse
import json
import sys

from .horizon import AccountNotFound, HorizonClient, HorizonError, NETWORKS
from .report import render_html, render_text
from .scoring import analyse
from .strkey import is_valid_account_id

def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stellar-pulse",
        description="Health-check report for any Stellar account (read-only, no API key).")
    parser.add_argument("accounts", nargs="+", help="Stellar account id(s), G...")
    parser.add_argument("--network", choices=sorted(NETWORKS), default="testnet")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON (agent interface)")
    parser.add_argument("--html", metavar="FILE", help="also write a standalone HTML report (first account)")
    args = parser.parse_args(argv)

    for account in args.accounts:
        if not is_valid_account_id(account):
            print(f"error: {account!r} is not a valid Stellar account id (G... StrKey)", file=sys.stderr)
            return 1
    client = HorizonClient(args.network)
    reports = []
    for account in args.accounts:
        try:
            reports.append(analyse(client.snapshot(account), args.network))
        except AccountNotFound:
            print(f"error: account {account} not found on {args.network} "
                  "(unfunded accounts do not exist on Stellar)", file=sys.stderr)
            return 2
        except HorizonError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    if args.json:
        payload = [r.to_dict() for r in reports]
        print(json.dumps(payload[0] if len(payload) == 1 else payload, indent=2))
    elif len(reports) == 1:
        print(render_text(reports[0]))
    else:  # comparison table
        print(f"{'account':<14}{'score':>7}  grade  headroom XLM  trustlines  tx/30d")
        for r in sorted(reports, key=lambda r: -r.score):
            f = r.facts
            print(f"{r.account_id[:6]}..{r.account_id[-4:]:<6}{r.score:7.1f}  {r.grade:<5}  "
                  f"{f['headroom_xlm']:>12.2f}  {f['trustlines_funded']:>10}  {f['transactions_last_30d']:>6}")
    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(render_html(reports[0]))
        print(f"HTML report written to {args.html}", file=sys.stderr)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
