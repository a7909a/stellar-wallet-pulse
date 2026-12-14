"""Transparent wallet-health scoring for Stellar accounts.

Score = Reserve headroom 25 + Asset diversity 20 + Activity 25
      + Reliability 15 + Maturity & setup 15   (total 100, grades A-F)

Every component is computed only from public Horizon data, and every
point is explained in the report so a human -- or another agent --
can audit the number instead of trusting it.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

BASE_RESERVE_XLM = 0.5  # current Stellar base reserve per subentry

def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None

def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))

@dataclass
class Component:
    name: str
    score: float
    maximum: float
    reasons: list = field(default_factory=list)

@dataclass
class HealthReport:
    account_id: str
    network: str
    generated_at: str
    score: float
    grade: str
    components: list
    facts: dict
    recommendations: list  # [{severity, action, why}]

    def to_dict(self) -> dict:
        return {
            "account_id": self.account_id, "network": self.network,
            "generated_at": self.generated_at, "score": round(self.score, 1),
            "grade": self.grade,
            "components": [{"name": c.name, "score": round(c.score, 1),
                            "maximum": c.maximum, "reasons": c.reasons}
                           for c in self.components],
            "facts": self.facts, "recommendations": self.recommendations,
        }

def _grade(score: float) -> str:
    for cutoff, grade in [(90, "A"), (75, "B"), (60, "C"), (45, "D")]:
        if score >= cutoff:
            return grade
    return "F"

def analyse(snapshot, network: str, now: datetime | None = None) -> HealthReport:
    now = now or datetime.now(timezone.utc)
    acct = snapshot.account
    balances = acct.get("balances", [])
    native = next((b for b in balances if b.get("asset_type") == "native"), {})
    xlm = float(native.get("balance", 0))
    trustlines = [b for b in balances if b.get("asset_type") != "native"
                  and b.get("asset_type") != "liquidity_pool_shares"]
    lp_shares = [b for b in balances if b.get("asset_type") == "liquidity_pool_shares"]
    nonempty = [b for b in trustlines if float(b.get("balance", 0)) > 0]
    empty = [b for b in trustlines if float(b.get("balance", 0)) == 0]
    subentries = int(acct.get("subentry_count", 0))
    min_reserve = (2 + subentries) * BASE_RESERVE_XLM
    headroom = xlm - min_reserve
    signers = acct.get("signers", [])
    home_domain = acct.get("home_domain") or None
    data_entries = acct.get("data", {}) or {}

    txs = snapshot.transactions
    tx_times = [t for t in (_parse_ts(t.get("created_at")) for t in txs) if t]
    last_tx = max(tx_times) if tx_times else None
    tx_30d = sum(1 for t in tx_times if (now - t).days < 30)
    successful = sum(1 for t in txs if t.get("successful", True))
    earliest = _parse_ts((snapshot.earliest_transaction or {}).get("created_at"))
    age_days = (now - earliest).days if earliest else None
    counterparties = set()
    for p in snapshot.payments:
        for key in ("from", "to", "funder", "account"):
            v = p.get(key)
            if v and v != acct.get("id"):
                counterparties.add(v)

    recs = []
    def rec(severity, action, why):
        recs.append({"severity": severity, "action": action, "why": why})

    # --- Reserve headroom (25): spendable XLM above the minimum reserve.
    # Log scale: 1 XLM of headroom is workable, 100+ is comfortable.
    if headroom <= 0:
        reserve_score = 0.0
        rec("critical", "Top up XLM immediately",
            f"Balance {xlm:.2f} XLM is at/below the {min_reserve:.1f} XLM minimum reserve; "
            "the account cannot pay fees or open trustlines.")
    else:
        reserve_score = 25 * _clamp(math.log10(1 + headroom) / 2, 0, 1)
        if headroom < 1:
            rec("warning", "Add a small XLM buffer",
                f"Only {headroom:.2f} XLM above the minimum reserve; one new trustline "
                f"locks {BASE_RESERVE_XLM} XLM.")
    reserve = Component("Reserve headroom", reserve_score, 25, [
        f"{xlm:.2f} XLM balance, {min_reserve:.1f} XLM minimum reserve "
        f"(2 + {subentries} subentries) x {BASE_RESERVE_XLM}, headroom {headroom:.2f} XLM"])

    # --- Asset diversity (20)
    diversity_score = _clamp(len(nonempty) * 5, 0, 15) + (5 if lp_shares else 0)
    diversity_score -= min(5, len(empty) * 1.5)  # empty trustlines lock reserve for nothing
    diversity_score = _clamp(diversity_score, 0, 20)
    if empty:
        rec("info", "Close empty trustlines",
            f"{len(empty)} trustline(s) hold 0 and lock "
            f"{len(empty) * BASE_RESERVE_XLM:.1f} XLM of reserve.")
    if not trustlines:
        rec("info", "Consider a stablecoin trustline",
            "Account holds only XLM; a USDC trustline is the usual first step for payments use.")
    diversity = Component("Asset diversity", diversity_score, 20, [
        f"{len(nonempty)} funded trustline(s), {len(empty)} empty, "
        f"{len(lp_shares)} liquidity-pool position(s)"])

    # --- Activity (25)
    activity_score = _clamp(tx_30d * 1.5, 0, 15)
    if last_tx:
        idle_days = (now - last_tx).days
        activity_score += 10 if idle_days < 7 else 7 if idle_days < 30 else 4 if idle_days < 90 else 0
        if idle_days >= 180:
            rec("warning", "Account looks dormant",
                f"Last transaction was {idle_days} days ago; confirm the keys are still controlled.")
    else:
        idle_days = None
    activity_score = _clamp(activity_score, 0, 25)
    activity = Component("Activity", activity_score, 25, [
        f"{tx_30d} transaction(s) in the last 30 days (of {len(txs)} sampled), "
        f"{len(counterparties)} distinct counterparties in recent payments"])

    # --- Reliability (15)
    if txs:
        rate = successful / len(txs)
        reliability_score = 15 * rate
        if rate < 0.9:
            rec("warning", "Investigate failed transactions",
                f"{len(txs) - successful} of {len(txs)} recent transactions failed; "
                "common causes are trustline limits, low balances or expired timebounds.")
    else:
        rate, reliability_score = None, 7.5
    reliability = Component("Reliability", reliability_score, 15, [
        "no transactions sampled" if rate is None
        else f"{successful}/{len(txs)} recent transactions succeeded ({rate:.0%})"])

    # --- Maturity & setup (15)
    maturity_score = 0.0
    if age_days is not None:
        maturity_score += 7 * _clamp(math.log10(1 + age_days) / math.log10(731), 0, 1)
    if home_domain:
        maturity_score += 3
    else:
        rec("info", "Set a home_domain",
            "A home_domain links the account to a stellar.toml and enables federation/SEP-29 checks.")
    if len(signers) > 1:
        maturity_score += 5
    elif xlm >= 1000:
        rec("warning", "Add a second signer",
            f"Single-signer account holding {xlm:.0f} XLM; multisig removes the single point of failure.")
        maturity_score += 1
    else:
        maturity_score += 2
    maturity = Component("Maturity & setup", _clamp(maturity_score, 0, 15), 15, [
        f"account age {age_days if age_days is not None else 'unknown'} day(s), "
        f"home_domain {home_domain or 'not set'}, {len(signers)} signer(s), "
        f"{len(data_entries)} data entr(ies)"])

    components = [reserve, diversity, activity, reliability, maturity]
    total = sum(c.score for c in components)
    severity_order = {"critical": 0, "warning": 1, "info": 2}
    recs.sort(key=lambda r: severity_order[r["severity"]])

    facts = {
        "xlm_balance": xlm, "minimum_reserve_xlm": min_reserve,
        "headroom_xlm": round(headroom, 4), "subentry_count": subentries,
        "trustlines_funded": len(nonempty), "trustlines_empty": len(empty),
        "assets": [{"asset": b.get("asset_code", "XLM"), "issuer": b.get("asset_issuer"),
                    "balance": b.get("balance")} for b in balances],
        "signers": len(signers), "home_domain": home_domain,
        "account_age_days": age_days,
        "last_transaction_at": last_tx.isoformat() if last_tx else None,
        "transactions_sampled": len(txs), "transactions_last_30d": tx_30d,
        "recent_success_rate": rate,
        "distinct_counterparties_recent": len(counterparties),
    }
    return HealthReport(acct.get("id", ""), network, now.isoformat(), total,
                        _grade(total), components, facts, recs)
