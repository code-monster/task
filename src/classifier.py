"""
LLM-based scam classifier for websites.
Uses Anthropic (Claude) to classify a site as SCAM or NOT_SCAM with reasoning.
"""

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Literal, Optional

logger = logging.getLogger(__name__)

# Truncate page content to avoid token limits
MAX_TEXT_LEN = 12000
MAX_TITLE_LEN = 200

CLASSIFICATION_SYSTEM = """You are a fraud and scam detection expert for TRM Labs. Your job is to classify websites as SCAM or NOT_SCAM based on their content and context.

Definition of SCAM for this task:
- Fake or impersonating cryptocurrency exchanges, wallets, or trading platforms
- Phishing sites designed to steal credentials or funds
- Investment / "pig butchering" scams promising unrealistic returns
- Sites that impersonate legitimate brands (e.g. Tesla, Coinbase) for crypto fraud
- Token or NFT scams with fake teams or fake audits
- Sites that exist primarily to collect crypto deposits into attacker-controlled addresses

NOT_SCAM includes:
- Legitimate businesses (e.g. real e-commerce, news, services) even if they mention crypto
- Clearly satirical or educational content
- Broken or inactive pages (classify as NOT_SCAM unless there is clear scam content)
- Generic error pages, park pages, or "under construction"

Respond with a JSON object only, no markdown:
{"classification": "SCAM" or "NOT_SCAM", "confidence": 0.0-1.0, "reasoning": "brief explanation"}"""


@dataclass
class ClassificationResult:
    classification: Literal["SCAM", "NOT_SCAM"]
    confidence: float
    reasoning: str


def _truncate(text: str, max_len: int) -> str:
    if not text:
        return ""
    text = text.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 50] + "\n... [truncated]"


def _build_user_message(url: str, title: str, body_text: str) -> str:
    title_s = _truncate(title, MAX_TITLE_LEN)
    body_s = _truncate(body_text, MAX_TEXT_LEN)
    return f"""URL: {url}

Page title: {title_s}

Page body text (excerpt):
{body_s}

Classify this website as SCAM or NOT_SCAM. Respond with JSON only: {"classification": "SCAM"|"NOT_SCAM", "confidence": number, "reasoning": "string"}"""


def _parse_response(raw: str) -> ClassificationResult:
    raw = raw.strip()
    # Remove markdown code block if present
    if raw.startswith("```"):
        raw = re.sub(r"^```\w*\n?", "", raw)
        raw = re.sub(r"\n?```\s*$", "", raw)
    data = json.loads(raw)
    cls = data.get("classification", "NOT_SCAM").upper()
    if cls not in ("SCAM", "NOT_SCAM"):
        cls = "NOT_SCAM"
    conf = float(data.get("confidence", 0.5))
    conf = max(0.0, min(1.0, conf))
    reasoning = str(data.get("reasoning", ""))[:500]
    return ClassificationResult(classification=cls, confidence=conf, reasoning=reasoning)


def classify_with_anthropic(url: str, title: str, body_text: str) -> ClassificationResult:
    try:
        from anthropic import Anthropic
    except ImportError:
        raise RuntimeError("anthropic package not installed. pip install anthropic")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY not set")
    client = Anthropic(api_key=key)
    msg = _build_user_message(url, title, body_text)
    response = client.messages.create(
        model="claude-3-5-haiku-20241022",
        max_tokens=500,
        system=CLASSIFICATION_SYSTEM,
        messages=[{"role": "user", "content": msg}],
    )
    raw = (response.content[0].text if response.content else "") or "{}"
    return _parse_response(raw)


def classify(url: str, title: str, body_text: str) -> ClassificationResult:
    """Classify using Anthropic (Claude). On failure returns NOT_SCAM with low confidence."""
    try:
        return classify_with_anthropic(url, title, body_text)
    except Exception as e:
        logger.warning("Classification failed for %s: %s", url, e)
        return ClassificationResult(
            classification="NOT_SCAM",
            confidence=0.0,
            reasoning=f"Classification failed: {str(e)[:200]}",
        )
