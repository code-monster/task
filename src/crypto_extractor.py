"""
Cryptocurrency address extraction for scam site analysis.
Extracts BTC, ETH, and TRON (USDT TRC-20 / USDC) addresses from text and HTML.
"""

import re
from dataclasses import dataclass
from typing import List, Set

# Base58 alphabet (excludes 0, O, I, l) - used inside [...] only
BASE58_CLASS = r"1-9A-HJ-NP-Za-km-z"

# Bitcoin: P2PKH (1), P2SH (3), Bech32 (bc1)
BTC_LEGACY = re.compile(r"\b(1[" + BASE58_CLASS + r"]{25,34})\b")
BTC_P2SH = re.compile(r"\b(3[" + BASE58_CLASS + r"]{25,34})\b")
BTC_BECH32 = re.compile(r"\b(bc1[a-z0-9]{39,59})\b")

# Ethereum / ERC-20 (USDT, USDC): 0x + 40 hex
ETH = re.compile(r"\b(0x[a-fA-F0-9]{40})\b")

# TRON / TRC-20 (USDT): T + 33 base58
TRON = re.compile(r"\b(T[" + BASE58_CLASS + r"]{33})\b")

# Aggregate patterns for scanning
ALL_PATTERNS = [
    ("BTC", BTC_LEGACY),
    ("BTC", BTC_P2SH),
    ("BTC", BTC_BECH32),
    ("ETH", ETH),
    ("TRON", TRON),
]


@dataclass
class CryptoAddress:
    chain: str  # BTC, ETH, TRON
    address: str
    raw_context: str = ""  # optional snippet for debugging


def _normalize_eth(addr: str) -> str:
    """Normalize ETH address to checksum-friendly form (lowercase for comparison)."""
    return addr.strip()


def _normalize_btc(addr: str) -> str:
    return addr.strip()


def _normalize_tron(addr: str) -> str:
    return addr.strip()


def extract_from_text(text: str, include_context: bool = False) -> List[CryptoAddress]:
    """
    Extract cryptocurrency addresses from plain text.
    Returns deduplicated list with chain and address.
    """
    if not text or not isinstance(text, str):
        return []
    seen: Set[tuple] = set()
    results: List[CryptoAddress] = []
    for chain, pattern in ALL_PATTERNS:
        for m in pattern.finditer(text):
            addr = m.group(1).strip()
            key = (chain, addr.lower() if chain == "ETH" else addr)
            if key in seen:
                continue
            seen.add(key)
            ctx = ""
            if include_context:
                start = max(0, m.start() - 20)
                end = min(len(text), m.end() + 20)
                ctx = text[start:end].replace("\n", " ")
            results.append(
                CryptoAddress(
                    chain=chain,
                    address=addr,
                    raw_context=ctx,
                )
            )
    return results


def extract_from_html(html: str, include_context: bool = False) -> List[CryptoAddress]:
    """
    Extract from HTML. Strips tags for regex; also scans common data attributes
    and placeholder patterns that might hide addresses.
    """
    if not html or not isinstance(html, str):
        return []
    # Strip script/style to reduce false positives from minified code
    html_clean = re.sub(r"<script[^>]*>[\s\S]*?</script>", " ", html, flags=re.I)
    html_clean = re.sub(r"<style[^>]*>[\s\S]*?</style>", " ", html_clean, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", html_clean)
    text = " ".join(text.split())
    addrs = extract_from_text(text, include_context=include_context)
    # Also run on raw HTML for addresses in attributes (e.g. data-address="0x...")
    raw_addrs = extract_from_text(html, include_context=False)
    seen = {(a.chain, a.address.lower() if a.chain == "ETH" else a.address) for a in addrs}
    for a in raw_addrs:
        key = (a.chain, a.address.lower() if a.chain == "ETH" else a.address)
        if key not in seen:
            seen.add(key)
            addrs.append(a)
    return addrs


def format_addresses_for_output(addresses: List[CryptoAddress]) -> List[dict]:
    """Convert to JSON-serializable list."""
    return [
        {"chain": a.chain, "address": a.address}
        for a in addresses
    ]
