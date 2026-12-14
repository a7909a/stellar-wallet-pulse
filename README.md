# Stellar Wallet Pulse

**Paste any Stellar account id. Get a transparent 0–100 health report — and a
prioritised action list an agent can execute on.**

Built for **Stellar Hacks: Full Orbit** (DoraHacks, Dec 2026). Read-only,
zero-dependency Python: no API keys, no paid services, no private keys ever.

## Who it is for

- **Wallet users** who want to know: am I about to get stuck below the minimum
  reserve? Are empty trustlines locking my XLM? Is this account dormant?
- **Agent builders**: `--json` is a stable machine interface — score,
  per-component reasons, facts, and severity-ranked recommendations
  (`critical` / `warning` / `info`) that an autonomous agent can act on or
  escalate, instead of scraping prose.
- **Support / onboarding teams** triaging many accounts at once
  (multi-account comparison table).

## Quick start

Requires Python ≥ 3.10. Nothing to install.

```bash
git clone https://github.com/a7909a/stellar-wallet-pulse
cd stellar-wallet-pulse

# Demo account on Stellar testnet (created for this hackathon, see below)
PYTHONPATH=src python3 -m stellar_pulse GBGYPUEAKHQVIHHVHEKYGNA76LDNS2DWE2LGUXUTPQVUEQXY57ZD5ZWO --network testnet

# Any mainnet account
PYTHONPATH=src python3 -m stellar_pulse <G...account> --network mainnet

# Agent interface (JSON) and standalone HTML report
PYTHONPATH=src python3 -m stellar_pulse <G...account> --network mainnet --json
PYTHONPATH=src python3 -m stellar_pulse <G...account> --html report.html

# Compare several accounts
PYTHONPATH=src python3 -m stellar_pulse <G...a> <G...b> --network testnet

# Tests (offline, fixture-based)
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Optional: `pip install .` provides the `stellar-pulse` command.

## The score (fully transparent)

| Component | Points | What it measures |
|---|---|---|
| Reserve headroom | 25 | Spendable XLM above the minimum reserve `(2 + subentries) × 0.5 XLM`, log-scaled. At/below reserve = 0 and a `critical` recommendation. |
| Asset diversity | 20 | Funded trustlines and liquidity-pool positions; empty trustlines are penalised (they lock reserve for nothing). |
| Activity | 25 | Transactions in the last 30 days + recency of the last transaction; dormancy ≥ 180 days is flagged. |
| Reliability | 15 | Success rate of the 50 most recent transactions. |
| Maturity & setup | 15 | Account age (earliest transaction), `home_domain`, multisig signers (single-signer + large balance is flagged). |

Grades: A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 45, else F. Every point carries a
human-readable reason in both text and JSON output — audit the number,
don't trust it.

Stellar-specific checks a generic "wallet score" would miss: minimum-reserve
headroom, reserve locked by empty trustlines, trustline vs. LP-share
balances, `home_domain`/stellar.toml linkage, signer count vs. balance at
risk, and unfunded accounts (which do not exist on Stellar — reported
cleanly, exit code 2). Account ids are validated locally with full StrKey
base32 + CRC16-XModem checksum verification before any network call.

## Live on Stellar testnet (verifiable)

Demo account: `GBGYPUEAKHQVIHHVHEKYGNA76LDNS2DWE2LGUXUTPQVUEQXY57ZD5ZWO`
Counterparty / PULSE issuer: `GBIDORAE4SLWT3WJJTTOQ7RNP5MPSG54HIBL5T4GOBO4TH7YIBGDSUTA`

Created and exercised on 2026-12-14 via friendbot + `scripts/seed_testnet.py`.
Verify any hash at `https://horizon-testnet.stellar.org/transactions/<hash>`
or on stellar.expert (testnet):

| Action | Transaction hash |
|---|---|
| Friendbot funds demo account | `0396f6829f7efe1003a289ecb41dc5d349a4583c6108ca124a1053f33e6ff748` |
| Friendbot funds counterparty | `7fa893fcbe8ce8711ad42033134fec555e7ad4a4cec57363f907d54d9905b213` |
| Payment 25 XLM demo → counterparty | `db504796300385075deea1399e8cd7f488b453b016b9486845fe6dbc04e604f3` |
| Change trustline (PULSE) | `bfff63bb2b475a37ae70a466df41bf3cdcda6ced543d00ca3a328a641d729ba9` |
| Payment 100 PULSE counterparty → demo | `117bb5902d18273e08a4d883e0c41f6149f91ffac255aa7cd1f1bfbf7fb6eadf` |
| Manage data `pulse.agent` | `f327879f281abddee1f393430526be496d698b92b272fa4360ce54cb5c5c6fd5` |
| Set home_domain | `467a02f36979c7d40d3cd614daba00e530b5661b145d20f20beb204977ab1ea9` |
| Payment 1.5 XLM demo → counterparty | `80f8a59532b6d0f199ca5fe2a9b8b080e15a5dea8db7f65ed3432cf294e88022` |

Sample output generated against this account lives in `examples/`
(`demo-report.txt`, `demo-report.json`, `demo-report.html`): score 69.5 (C) —
a brand-new account, so maturity is honestly low while reserve, activity and
reliability are strong.

Reproduce the on-chain setup yourself (free testnet XLM, fresh keys):

```bash
pip install stellar-sdk   # only the seed script needs it
python3 scripts/seed_testnet.py
```

## How it works

```
account id ──► StrKey validation (local, CRC16)
           ──► Horizon REST (public, no key): account, 50 recent txs,
               50 recent payments, earliest tx
           ──► scoring engine (pure function, unit-tested)
           ──► text / JSON / HTML + prioritised recommendations
```

- `src/stellar_pulse/horizon.py` — read-only Horizon client (stdlib only)
- `src/stellar_pulse/scoring.py` — the transparent score + recommendation engine
- `src/stellar_pulse/report.py` — terminal and standalone-HTML rendering
- `src/stellar_pulse/cli.py` — CLI, comparison mode, exit codes (0/1/2)
- `src/stellar_pulse/strkey.py` — StrKey checksum validation
- `tests/test_pulse.py` — 9 offline unit tests

## Honest limitations

- Activity/reliability sample the **50 most recent** transactions — a
  recent-window view, not lifetime statistics.
- No price oracle: balances are reported in native units, not USD. (Deliberate:
  zero paid APIs; a price feed is the obvious next step.)
- Soroban contract balances / smart-account state are not yet inspected —
  classic accounts only.
- The multisig warning uses a flat 1,000 XLM threshold, so it also fires on
  testnet demo accounts holding worthless test XLM.
- Scores are heuristics for triage, not financial advice.

## Roadmap

Price-aware balances via a free oracle · Soroban/smart-account inspection ·
watch mode with alerts (reserve crossing, dormancy) · hosted report page ·
SEP-29 memo checks for exchange-bound payments.

## License

MIT
