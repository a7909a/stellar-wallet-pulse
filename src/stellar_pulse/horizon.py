"""Read-only Horizon client (stdlib urllib only, no API key, no paid services)."""
from __future__ import annotations
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

NETWORKS = {
    "testnet": "https://horizon-testnet.stellar.org",
    "mainnet": "https://horizon.stellar.org",
}
_UA = {"User-Agent": "stellar-wallet-pulse/0.1 (+https://github.com/a7909a/stellar-wallet-pulse)"}

class HorizonError(Exception):
    pass

class AccountNotFound(HorizonError):
    pass

@dataclass
class AccountSnapshot:
    account: dict
    transactions: list = field(default_factory=list)      # most recent first
    payments: list = field(default_factory=list)          # most recent first
    earliest_transaction: dict | None = None

class HorizonClient:
    def __init__(self, network: str = "testnet", base_url: str | None = None, timeout: float = 20.0):
        if network not in NETWORKS and base_url is None:
            raise ValueError(f"unknown network {network!r}; choose from {sorted(NETWORKS)}")
        self.network = network
        self.base_url = (base_url or NETWORKS[network]).rstrip("/")
        self.timeout = timeout

    def _get(self, path: str) -> dict:
        req = urllib.request.Request(self.base_url + path, headers=_UA)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise AccountNotFound(f"not found on {self.network}: {path}") from exc
            raise HorizonError(f"Horizon HTTP {exc.code} for {path}") from exc
        except urllib.error.URLError as exc:
            raise HorizonError(f"cannot reach Horizon ({self.base_url}): {exc.reason}") from exc

    def snapshot(self, account_id: str, tx_limit: int = 50) -> AccountSnapshot:
        account = self._get(f"/accounts/{account_id}")
        txs = self._get(f"/accounts/{account_id}/transactions?order=desc&limit={tx_limit}")
        payments = self._get(f"/accounts/{account_id}/payments?order=desc&limit={tx_limit}")
        earliest = self._get(f"/accounts/{account_id}/transactions?order=asc&limit=1")
        earliest_records = earliest.get("_embedded", {}).get("records", [])
        return AccountSnapshot(
            account=account,
            transactions=txs.get("_embedded", {}).get("records", []),
            payments=payments.get("_embedded", {}).get("records", []),
            earliest_transaction=earliest_records[0] if earliest_records else None,
        )
