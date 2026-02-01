"""
Browser agent for visiting URLs in a sandboxed environment.
Uses Playwright for navigation, content extraction, optional form interaction, and screenshots.
"""

import asyncio
import base64
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

from playwright.async_api import async_playwright, Browser, Page, TimeoutError as PlaywrightTimeout

logger = logging.getLogger(__name__)

# Default timeout (ms)
DEFAULT_TIMEOUT = int(os.environ.get("PAGE_TIMEOUT", "30")) * 1000
HEADLESS = os.environ.get("HEADLESS", "true").lower() in ("1", "true", "yes")


@dataclass
class PageResult:
    url: str
    final_url: str
    title: str
    body_text: str
    html: str
    screenshot_path: Optional[str] = None
    screenshot_b64: Optional[str] = None
    error: Optional[str] = None
    status: Optional[int] = None


def _sanitize_filename(url: str) -> str:
    """Create a safe filename from URL for screenshots."""
    parsed = urlparse(url)
    name = (parsed.netloc or "unknown") + (parsed.path or "")
    name = re.sub(r"[^\w\-.]", "_", name)[:100]
    return name or "page"


async def _try_click_login_or_deposit(page: Page, timeout: int) -> None:
    """
    Optionally click common CTAs that might reveal crypto addresses
    (e.g. 'Deposit', 'Wallet', 'Login'). One attempt per page to avoid loops.
    """
    selectors = [
        "a[href*='deposit'], button:has-text('Deposit'), [data-testid*='deposit']",
        "a[href*='wallet'], button:has-text('Wallet')",
        "a[href*='login'], button:has-text('Login'), a:has-text('Log in')",
        "button:has-text('Connect'), a:has-text('Connect Wallet')",
    ]
    for sel in selectors:
        try:
            el = page.locator(sel).first
            if await el.count() > 0 and await el.is_visible():
                await el.click(timeout=min(5000, timeout))
                await page.wait_for_timeout(2000)
                return
        except Exception:
            continue


async def fetch_page(
    browser: Browser,
    url: str,
    timeout_ms: int = DEFAULT_TIMEOUT,
    screenshot_dir: Optional[Path] = None,
    take_screenshot: bool = True,
    try_reveal_cta: bool = True,
) -> PageResult:
    """
    Visit URL, optionally click one CTA to reveal addresses, extract text/HTML, optionally save screenshot.
    """
    context = await browser.new_context(
        viewport={"width": 1280, "height": 720},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        ignore_https_errors=True,
        java_script_enabled=True,
    )
    page = await context.new_page()
    final_url = url
    title = ""
    body_text = ""
    html = ""
    error_msg: Optional[str] = None
    status: Optional[int] = None
    screenshot_path: Optional[str] = None
    screenshot_b64: Optional[str] = None

    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        if response:
            status = response.status
        final_url = page.url
        title = await page.title() or ""
        await page.wait_for_timeout(1500)

        if try_reveal_cta:
            await _try_click_login_or_deposit(page, timeout_ms)

        body_text = await page.evaluate("""() => document.body?.innerText || ''""")
        html = await page.content()

        if take_screenshot:
            try:
                buf = await page.screenshot(type="png", full_page=False)
                screenshot_b64 = base64.b64encode(buf).decode("ascii")
                if screenshot_dir:
                    screenshot_dir.mkdir(parents=True, exist_ok=True)
                    safe_name = _sanitize_filename(final_url) + ".png"
                    fp = screenshot_dir / safe_name
                    fp.write_bytes(buf)
                    screenshot_path = str(fp)
            except Exception as e:
                logger.warning("Screenshot failed for %s: %s", url, e)
    except PlaywrightTimeout:
        error_msg = "Navigation timeout"
        try:
            body_text = await page.evaluate("""() => document.body?.innerText || ''""")
            html = await page.content()
            final_url = page.url
        except Exception:
            pass
    except Exception as e:
        error_msg = str(e)
        try:
            body_text = await page.evaluate("""() => document.body?.innerText || ''""")
            html = await page.content()
            final_url = page.url
        except Exception:
            pass
    finally:
        await context.close()

    return PageResult(
        url=url,
        final_url=final_url,
        title=title,
        body_text=body_text or "",
        html=html or "",
        screenshot_path=screenshot_path,
        screenshot_b64=screenshot_b64,
        error=error_msg,
        status=status,
    )


async def fetch_pages_batch(
    browser: Browser,
    urls: List[str],
    screenshot_dir: Optional[Path] = None,
    take_screenshot: bool = True,
    try_reveal_cta: bool = True,
    concurrency: int = 3,
) -> List[PageResult]:
    """Process URLs with limited concurrency to avoid resource exhaustion."""
    sem = asyncio.Semaphore(concurrency)

    async def one(url: str) -> PageResult:
        async with sem:
            return await fetch_page(
                browser,
                url,
                screenshot_dir=screenshot_dir,
                take_screenshot=take_screenshot,
                try_reveal_cta=try_reveal_cta,
            )

    return await asyncio.gather(*[one(u) for u in urls], return_exceptions=False)
