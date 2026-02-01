# TRM Labs Scam Detection Agent

An **agentic system** that autonomously analyzes a list of websites to classify them as **SCAM** or **NOT_SCAM** and extract **cryptocurrency addresses** (BTC, ETH, USDT/USDC TRC-20 and ERC-20) from scam sites—including addresses that may only appear after navigating the site or interacting with login/deposit flows.

## Quick Start

### 1. Environment

- **Python 3.10+**
- Create a virtual environment (recommended):

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # macOS/Linux
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure API Key

Copy the example env and set your LLM API key:

```bash
copy .env.example .env
```

Edit `.env` and set your **Anthropic (Claude) API key**:

- `ANTHROPIC_API_KEY=sk-ant-...`

Optional: `PAGE_TIMEOUT=30`, `HEADLESS=true`.

### 4. Run the Agent

Process all URLs in `urls.txt` (160 targets):

```bash
python run_agent.py
```

**Quick test** (e.g. first 2 URLs only, to verify setup without burning API/network):

```bash
python run_agent.py --limit 2
```

Options:

- `--urls path/to/urls.txt` — custom URL list
- `--output-dir path/to/output` — where to write `results.json` and screenshots (default: `output/`)
- `--no-screenshots` — skip saving screenshots
- `--batch-size 20` — URLs per batch (default 20)

Output:

- **`output/results.json`** — full classification and extracted addresses per URL
- **`output/screenshots/`** — one PNG per visited page (optional; see Bonus)

---

## Sharing & Running Online (Deployment)

Use this section to share the project with a friend or run it on a cloud server.

### How to share the project

1. **Zip the folder** (exclude `.venv` and `output/` to keep it small), or  
2. **Push to GitHub** and share the repo link.  
   - Add a `.gitignore` with: `.venv/`, `output/`, `.env`, `__pycache__/`, `*.pyc`

### Running online (e.g. cloud VM)

The agent needs a machine with Python, a browser (Chromium), and network access. Good options: **AWS EC2**, **Google Cloud VM**, **Azure VM**, **DigitalOcean Droplet**, or **Replit** (with a paid plan for background/long runs).

**Example: Ubuntu Linux on a cloud VM**

```bash
# 1. Install Python 3.10+ and pip (if not already)
sudo apt update
sudo apt install -y python3 python3-pip python3-venv

# 2. Clone or upload the project, then go into the folder
cd trm

# 3. Create virtualenv and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
playwright install-deps   # installs system libs for Chromium on Linux

# 4. Set your API key (use your provider’s key)
cp .env.example .env
nano .env   # set ANTHROPIC_API_KEY=sk-ant-...

# 5. Run (quick test)
python run_agent.py --limit 2

# 6. Run full list
python run_agent.py
```

After the run, download **`output/results.json`** (and optionally **`output/screenshots/`**) from the server (e.g. `scp`, SFTP, or your cloud’s file download).

### Optional: Run with Docker

If your friend has Docker, they can run the agent in a container without installing Python or Chromium on the host.

Create a **`Dockerfile`** in the project root:

```dockerfile
FROM mcr.microsoft.com/playwright/python:v1.40.0-jammy
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# API key via env at run time: docker run -e ANTHROPIC_API_KEY=sk-ant-...
CMD ["python", "run_agent.py"]
```

Build and run:

```bash
docker build -t trm-scam-agent .
docker run -v $(pwd)/output:/app/output -e ANTHROPIC_API_KEY=sk-ant-... trm-scam-agent
```

Results will appear in `./output/` on the host.

### Security notes for online use

- Run the agent in an **isolated environment** (VM or container); it visits potentially malicious URLs.
- **Never commit `.env`** or API keys to git; use environment variables or a secrets manager on the server.
- Prefer a **private repo** or **zip + secure channel** when sharing so URLs and results are not exposed publicly.

### Is it safe to share this repo privately?

**Yes, if you:**

1. **Do not commit `.env`** — It’s in `.gitignore`; only share `.env.example` (no real keys). Your friend adds their own `ANTHROPIC_API_KEY` locally.
2. **Do not commit `output/results.json` or `output/screenshots/`** — They’re in `.gitignore`; they can contain which URLs were classified as scams and extracted addresses. Your friend will generate their own when they run the agent.
3. **Share without `.venv`** — When zipping, exclude `.venv/` so the archive stays small and you don’t ship installed packages.
4. **Use a private repo or secure channel** — If you use GitHub/GitLab, make the repo **private**. If you send a zip, use a secure channel (not public links).

**What’s in the repo by default:** Only code, `urls.txt` (the 160 target URLs), and `.env.example` (placeholder `ANTHROPIC_API_KEY=sk-ant-...`). No real API keys, no classification results, no screenshots. Your friend needs to add their own API key and run the agent themselves.

---

## System Design and Architecture

### High-Level Flow

1. **Load URLs** from a text file (one URL per line).
2. **Browser phase** (Playwright, Chromium):
   - Visit each URL in batches with limited concurrency.
   - Wait for DOM; optionally click one “Deposit”/“Wallet”/“Login” CTA to reveal addresses.
   - Capture title, body text, and full HTML.
   - Optionally take a screenshot per page and save to `output/screenshots/`.
3. **Classification phase** (LLM):
   - Send URL + title + truncated body text to Anthropic (Claude) for classification.
   - Receive **SCAM** / **NOT_SCAM**, confidence, and short reasoning.
4. **Extraction phase**:
   - Run regex-based extractors on body text and HTML for BTC, ETH, and TRON addresses.
   - Deduplicate and attach chain (BTC/ETH/TRON) to each address.
5. **Output**:
   - One JSON file with per-URL classification, confidence, reasoning, extracted addresses, and optional screenshot path.

### Components

| Component | Role |
|-----------|------|
| **`run_agent.py`** | Entry point; loads URLs, runs async browser batches, calls classifier and extractor, writes JSON. |
| **`src/browser_agent.py`** | Playwright-based fetcher: visit URL, optional CTA click, extract text/HTML, optional screenshot. |
| **`src/classifier.py`** | LLM wrapper (Anthropic Claude Haiku); returns SCAM/NOT_SCAM + confidence + reasoning. |
| **`src/crypto_extractor.py`** | Regex extraction for Bitcoin (P2PKH, P2SH, Bech32), Ethereum/ERC-20, and TRON/TRC-20 addresses. |

### Scam Definition (Assumptions)

The LLM is prompted with this working definition of **SCAM** for this task:

- Fake or impersonating crypto exchanges, wallets, or trading platforms  
- Phishing sites aimed at stealing credentials or funds  
- Investment / “pig butchering” scams with unrealistic returns  
- Sites impersonating legitimate brands (e.g. Tesla, Coinbase) for crypto fraud  
- Token/NFT scams with fake teams or audits  
- Sites whose primary purpose is to collect crypto into attacker-controlled addresses  

**NOT_SCAM** includes: legitimate businesses, satire/education, broken or inactive pages (unless clearly scam), generic error/park pages.

### Security / Sandboxing

- The agent is intended to run in a **sandboxed or isolated environment** (e.g. VM, container, restricted host) because it visits potentially malicious URLs.
- Playwright runs a real Chromium instance; ignore HTTPS errors is enabled only to avoid certificate failures on suspicious sites—run in a dedicated environment.
- No sensitive credentials are stored in code; API keys come from `.env`.

---

## Alternative Approaches Considered

1. **Headless browser vs static fetch**  
   Static HTTP fetch (e.g. `requests`) would miss content rendered by JavaScript and any addresses revealed only after clicking “Deposit” or “Login”. Playwright was chosen so we can navigate and optionally interact with one CTA per page.

2. **Rule-based vs LLM classification**  
   Rule-based heuristics (e.g. “contains ‘deposit’ + crypto address”) are fast but brittle and high false-positive on legitimate crypto sites. An LLM can use page context (title, copy, branding) to distinguish scam from legitimate. We use a single LLM call per page with a strict JSON response format.

3. **Crypto extraction: regex vs on-chain checks**  
   Regex is used for speed and offline operation; we do not validate addresses on-chain. Adding a validation step (e.g. checksum or chain RPC) would improve precision but add latency and external dependencies.

4. **Synchronous vs async browser**  
   Processing 160 URLs sequentially would be slow. We use `asyncio` and a semaphore-limited batch of concurrent Playwright pages to balance throughput and resource use.

---

## What’s Unique or Creative

- **One-click CTA reveal**: After loading, the browser agent looks for a single “Deposit”, “Wallet”, or “Login” button/link and clicks it once, then re-captures the page. This often surfaces wallet addresses that are hidden on the initial view.
- **Dual extraction**: Addresses are taken from both plain text (body) and raw HTML (e.g. `data-address="0x..."`), then merged and deduplicated.
- **Anthropic (Claude)** for classification; single API key in `.env`.
- **Graceful degradation**: Timeouts or fetch errors still produce a result row (with `page_error`); classification failures default to NOT_SCAM with 0 confidence and reasoning explaining the failure.

---

## Required Output Format

`output/results.json` has the following structure:

- **`summary`**: `total_urls`, `scam_count`, `not_scam_count`
- **`results`**: array of objects, one per URL:
  - **`url`** / **`final_url`**: requested and final URL after redirects
  - **`classification`**: `"SCAM"` or `"NOT_SCAM"`
  - **`confidence`**: 0.0–1.0
  - **`reasoning`**: short explanation
  - **`extracted_crypto_addresses`**: list of `{ "chain": "BTC"|"ETH"|"TRON", "address": "..." }`
  - **`page_error`** (if any): e.g. timeout
  - **`http_status`**: HTTP status code if available
  - **`screenshot_path`** (optional): path to PNG for that URL when screenshots are enabled

---

## Bonus: Screenshots of Scam Sites

When run **without** `--no-screenshots`:

- Every visited page gets a screenshot saved under **`output/screenshots/`**.
- Filenames are derived from the final URL (sanitized for the filesystem).
- For **SCAM** sites, the same screenshot that shows the page (and any visible crypto address) is the one referenced in `results[].screenshot_path`.

So each scam site has a screenshot in context; you can open the PNG to see the crypto address in context. With more time (see below), we could save screenshots only for SCAM pages or add a second screenshot after clicking “Deposit” to maximize chance of capturing the address.

---

## What I Would Do With More Time

1. **Scam-only screenshots**: Save screenshots only when classification is SCAM, and optionally a second screenshot after the “Deposit”/“Wallet” click to capture address-in-context.
2. **Stronger address validation**: Optional checksum validation (e.g. for ETH) or lightweight on-chain checks to filter obvious false positives.
3. **Retries and backoff**: Retry failed fetches or rate-limited LLM calls with exponential backoff (e.g. using `tenacity`).
4. **Structured login flow**: For sites that require login to see addresses, integrate a small “login attempt” step (e.g. try common test credentials or detect login form and snapshot it for manual review).
5. **Parallel LLM and browser**: Run classification and extraction in parallel with the next batch of browser fetches to reduce wall-clock time.
6. **Configurable scam criteria**: Allow loading custom scam-definition prompts or rules per run for different campaigns (e.g. only investment scams, or only exchange impersonation).

---

## File Layout

```
trm/
├── README.md
├── requirements.txt
├── .env.example
├── urls.txt              # 160 target URLs
├── run_agent.py          # Main entry point
├── src/
│   ├── __init__.py
│   ├── browser_agent.py  # Playwright fetch + optional CTA click + screenshot
│   ├── classifier.py     # LLM scam classification (Anthropic Claude)
│   └── crypto_extractor.py  # BTC/ETH/TRON address extraction
└── output/               # Created at run time
    ├── results.json
    └── screenshots/       # One PNG per page (if enabled)
```

---

## License and Disclaimer

This project is for authorized fraud and scam research only. Ensure you have appropriate permission and run the agent in a safe, isolated environment when visiting unknown or potentially malicious URLs.
