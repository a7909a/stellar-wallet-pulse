"""Stellar StrKey validation (base32 + CRC16-XModem), zero dependencies."""
from __future__ import annotations
import base64

def _crc16_xmodem(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc

def is_valid_account_id(address: str) -> bool:
    """True if `address` is a well-formed Stellar account id (G... StrKey)."""
    if not isinstance(address, str) or len(address) != 56 or not address.startswith("G"):
        return False
    try:
        raw = base64.b32decode(address)
    except Exception:
        return False
    if len(raw) != 35 or raw[0] != 6 << 3:  # version byte: account id = 48
        return False
    payload, checksum = raw[:-2], raw[-2:]
    return _crc16_xmodem(payload).to_bytes(2, "little") == checksum
