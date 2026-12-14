"""Render a HealthReport as terminal text or a standalone HTML page."""
from __future__ import annotations
import html

def _bar(score: float, maximum: float, width: int = 24) -> str:
    filled = round(width * score / maximum) if maximum else 0
    return "#" * filled + "-" * (width - filled)

def render_text(report) -> str:
    lines = [
        f"Stellar Wallet Pulse -- {report.network}",
        f"Account : {report.account_id}",
        f"Score   : {report.score:.1f} / 100  (grade {report.grade})",
        "",
    ]
    for c in report.components:
        lines.append(f"{c.name:<18} [{_bar(c.score, c.maximum)}] {c.score:5.1f}/{c.maximum:.0f}")
        for reason in c.reasons:
            lines.append(f"                   {reason}")
    f = report.facts
    lines += ["", "Facts",
              f"  XLM balance        : {f['xlm_balance']:.2f} (headroom {f['headroom_xlm']:.2f} above reserve)",
              f"  Trustlines         : {f['trustlines_funded']} funded, {f['trustlines_empty']} empty",
              f"  Account age        : {f['account_age_days']} day(s); last tx {f['last_transaction_at']}",
              f"  Activity           : {f['transactions_last_30d']} tx in 30d, "
              f"{f['distinct_counterparties_recent']} recent counterparties",
              f"  Signers/home_domain: {f['signers']} / {f['home_domain'] or 'not set'}"]
    if report.recommendations:
        lines += ["", "Recommendations (agent action list)"]
        for r in report.recommendations:
            lines.append(f"  [{r['severity'].upper()}] {r['action']} -- {r['why']}")
    else:
        lines += ["", "Recommendations: none -- this account looks well set up."]
    return "\n".join(lines)

def render_html(report) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(c.name)}</td><td>{c.score:.1f}/{c.maximum:.0f}</td>"
        f"<td><div class='bar'><div style='width:{100*c.score/c.maximum:.0f}%'></div></div></td>"
        f"<td>{html.escape('; '.join(c.reasons))}</td></tr>"
        for c in report.components)
    recs = "".join(
        f"<li><b>[{html.escape(r['severity'].upper())}] {html.escape(r['action'])}</b> -- "
        f"{html.escape(r['why'])}</li>" for r in report.recommendations) or "<li>None.</li>"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Stellar Wallet Pulse -- {report.score:.0f}/100</title>
<style>body{{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 1rem}}
.bar{{background:#e5e7eb;height:12px;width:180px;border-radius:6px}}
.bar div{{background:#0b7285;height:12px;border-radius:6px}}
table{{border-collapse:collapse}}td{{padding:.4rem .6rem;border-bottom:1px solid #e5e7eb}}
code{{word-break:break-all}}</style></head><body>
<h1>Stellar Wallet Pulse</h1>
<p>Account <code>{html.escape(report.account_id)}</code> on {html.escape(report.network)}<br>
<b>Score {report.score:.1f}/100 (grade {report.grade})</b> -- generated {html.escape(report.generated_at)}</p>
<table>{rows}</table><h2>Recommendations</h2><ul>{recs}</ul>
<p><small>Read-only report from public Horizon data. Not financial advice.</small></p>
</body></html>"""
