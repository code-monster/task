#!/usr/bin/env python3
"""
TRM Labs Scam Detection Agent — main entry point.
Processes a list of URLs: classifies each as SCAM/NOT_SCAM and extracts crypto addresses.
"""

import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

# Ensure src is on path
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from src.browser_agent import fetch_pages_batch
from src.classifier import classify
from src.crypto_extractor import extract_from_html, extract_from_text, format_addresses_for_output
from playwright.async_api import async_playwright

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_URLS_FILE = Path(__file__).parent / "urls.txt"
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "output"
SCREENSHOTS_SUBDIR = "screenshots"


def load_urls(path: Path) -> list[str]:
    urls = []
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and (line.startswith("http://") or line.startswith("https://")):
            urls.append(line)
    return urls


def build_result_entry(page_result, classification_result, addresses: list) -> dict:
    """Build one result entry for the output JSON."""
    entry = {
        "url": page_result.url,
        "final_url": page_result.final_url,
        "classification": classification_result.classification,
        "confidence": round(classification_result.confidence, 2),
        "reasoning": classification_result.reasoning[:500] if classification_result.reasoning else "",
        "extracted_crypto_addresses": addresses,
        "page_error": page_result.error,
        "http_status": page_result.status,
    }
    if page_result.screenshot_path:
        entry["screenshot_path"] = page_result.screenshot_path
    return entry


async def run_async(urls: list[str], output_dir: Path, take_screenshots: bool, batch_size: int):
    screenshot_dir = output_dir / SCREENSHOTS_SUBDIR if take_screenshots else None
    results = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=os.environ.get("HEADLESS", "true").lower() in ("1", "true", "yes"))
        try:
            for i in range(0, len(urls), batch_size):
                batch = urls[i : i + batch_size]
                logger.info("Fetching batch %d–%d of %d URLs", i + 1, i + len(batch), len(urls))
                page_results = await fetch_pages_batch(
                    browser,
                    batch,
                    screenshot_dir=screenshot_dir,
                    take_screenshot=take_screenshots,
                    try_reveal_cta=True,
                    concurrency=3,
                )
                for j, pr in enumerate(page_results):
                    url = batch[j]
                    # Classify using title + body text
                    cls_result = classify(pr.url, pr.title or "", pr.body_text or "")
                    # Extract addresses from body and HTML (only from scam pages we still extract for reporting; we include all in output)
                    addrs_text = extract_from_text(pr.body_text or "")
                    addrs_html = extract_from_html(pr.html or "")
                    seen = set()
                    combined = []
                    for a in addrs_text + addrs_html:
                        key = (a.chain, a.address.lower() if a.chain == "ETH" else a.address)
                        if key not in seen:
                            seen.add(key)
                            combined.append(a)
                    addresses_formatted = format_addresses_for_output(combined)
                    entry = build_result_entry(pr, cls_result, addresses_formatted)
                    results.append(entry)
                    logger.info(
                        "%s %s (confidence=%.2f) — %d address(es)",
                        pr.url[:50],
                        cls_result.classification,
                        cls_result.confidence,
                        len(addresses_formatted),
                    )
        finally:
            await browser.close()

    output_dir.mkdir(parents=True, exist_ok=True)
    out_file = output_dir / "results.json"
    payload = {
        "summary": {
            "total_urls": len(urls),
            "scam_count": sum(1 for r in results if r["classification"] == "SCAM"),
            "not_scam_count": sum(1 for r in results if r["classification"] == "NOT_SCAM"),
        },
        "results": results,
    }
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    logger.info("Wrote %s", out_file)
    return results, out_file


def main():
    parser = argparse.ArgumentParser(description="TRM Labs Scam Detection Agent")
    parser.add_argument("--urls", type=Path, default=DEFAULT_URLS_FILE, help="Path to file with URLs (one per line)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output directory for results.json and screenshots")
    parser.add_argument("--no-screenshots", action="store_true", help="Disable saving screenshots for each page")
    parser.add_argument("--batch-size", type=int, default=20, help="Number of URLs per browser batch (default 20)")
    parser.add_argument("--limit", type=int, default=0, help="Process only first N URLs (0 = all). Useful for testing.")
    args = parser.parse_args()

    if not args.urls.exists():
        logger.error("URLs file not found: %s", args.urls)
        sys.exit(1)

    urls = load_urls(args.urls)
    if args.limit and args.limit > 0:
        urls = urls[: args.limit]
        logger.info("Limited to first %d URLs", len(urls))
    logger.info("Loaded %d URLs from %s", len(urls), args.urls)

    results, out_file = asyncio.run(
        run_async(
            urls,
            args.output_dir,
            take_screenshots=not args.no_screenshots,
            batch_size=args.batch_size,
        )
    )
    print(f"Done. Results: {out_file}")


if __name__ == "__main__":
    main()
