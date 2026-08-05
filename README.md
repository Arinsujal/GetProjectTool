# 🎯 GetProject — AI-Powered Business Lead Generation Tool

> Find cafes, restaurants & bars with weak websites. Get verified owner emails. Land freelance clients.

![Python](https://img.shields.io/badge/Python-3.11+-blue) ![React](https://img.shields.io/badge/React-18-61DAFB) ![Cost](https://img.shields.io/badge/API_Cost-$0%2Fmonth-green) ![Leads](https://img.shields.io/badge/Per_Run-20_unique_leads-orange)

---

## What It Does

GetProject is a multi-agent AI pipeline that:

1. **Discovers** cafes, restaurants & bars in USA, UK, Australia, Canada, India (via OpenStreetMap)
2. **Audits** their websites for performance, design, SEO, and UX problems (free APIs)
3. **Mines** owner/founder emails from websites, WHOIS records, and email pattern generation
4. **Verifies** emails via DNS + SMTP handshake (no email sent — just confirms deliverability)
5. **Exports** exactly 20 unique high-potential leads per run as a timestamped CSV

Every run produces **20 NEW businesses** — never a repeat, guaranteed by SQLite deduplication.

---

## Quick Start

### 1. Prerequisites
- Python 3.11+
- Node.js 18+
- Git

### 2. Install Dependencies

```bash
# Clone / navigate to project
cd getProject_tool

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers (for screenshots)
playwright install chromium

# Install frontend dependencies
cd frontend && npm install && cd ..
```

### 3. Configure API Keys (Optional but Recommended)

```bash
# Copy the example env file
copy .env.example .env
```

Edit `.env` with your free API keys:

| Key | Where to Get | Why |
|---|---|---|
| `PAGESPEED_API_KEY` | [Google Cloud Console](https://console.cloud.google.com/apis/credentials) → Enable PageSpeed Insights API | Performance scoring (25k free/day) |
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) | AI design scoring via Vision (free tier) |

> **Note:** The tool works without API keys — PageSpeed scores will be skipped and design scoring will use rule-based fallback. You'll still get emails, WHOIS data, and opportunity scores.

### 4. Run the Pipeline

```bash
# From project root — run with random city
python -m backend.pipeline

# Target specific country
python -m backend.pipeline --country GB

# Target specific city
python -m backend.pipeline --city "New York" --country US

# Specify lead count (default: 20)
python -m backend.pipeline --count 20
```

CSV files appear in the `exports/` folder.

### 5. Launch the Dashboard

```bash
# Terminal 1: Start backend API
uvicorn backend.api.main:app --reload --port 8000

# Terminal 2: Start frontend
cd frontend && npm run dev
```

Open [http://localhost:5173](http://localhost:5173)

---

## Architecture

```
GetProject Pipeline
├── Discovery Agent      → OpenStreetMap Overpass API (free, no limits)
├── Website Audit Agent  → PageSpeed Insights + Playwright + Gemini Vision
├── Contact Mining Agent → Website scraping + WHOIS + Email patterns
├── Verification Agent   → DNS/MX check + SMTP handshake
└── Report Agent         → CSV export + SQLite deduplication
```

All agents are orchestrated by **LangGraph StateGraph** — a production-grade stateful pipeline with error recovery and conditional routing.

---

## How Deduplication Works

Every business found is hashed (`business_name + city`) and stored in `data/getproject.db`. When the pipeline runs, it automatically skips any business it has seen before. This means:

- Run 1: Gets businesses 1–20 from London
- Run 2: Gets businesses 21–40 from London (completely new)
- Run 3: Tries a different city to find more

You never see the same business twice.

---

## How Opportunity Scoring Works

Each business gets a score from **0–100** where higher = better opportunity:

| Score | Meaning | Priority |
|---|---|---|
| 80–100 | No website OR severe problems | 🔴 Critical — contact immediately |
| 60–79 | Significant issues | 🟠 High — strong pitch opportunity |
| 40–59 | Moderate issues | 🟡 Medium — decent opportunity |
| 0–39 | Site is mostly fine | ⚪ Low — skip |

**Only scores ≥ 60 are exported** (configurable via `.env`).

**Formula:**
```
Score = Performance_weakness × 0.25
      + Design_weakness × 0.30
      + SEO_weakness × 0.20
      + Accessibility_weakness × 0.15
      + Template_site_bonus + No_SSL_bonus
```

---

## Email Finding Strategy

The tool uses a 3-tier cascading approach (all free):

1. **Website Scraping** — Finds `mailto:` links on `/contact`, `/about`, `/team` pages. Filters out generic emails (info@, contact@, hello@, etc.). Keeps personal-looking emails.

2. **WHOIS Lookup** — Queries domain registrant contact. Works best for US, AU, IN domains. EU domains are often GDPR-protected.

3. **Pattern Generation + SMTP** — If owner name is found on the site, generates email patterns (`firstname@domain.com`, `f.lastname@domain.com`) and verifies each via SMTP handshake.

---

## Target Countries

| Flag | Country | Notes |
|---|---|---|
| 🇺🇸 | United States | Best WHOIS data, most OSM coverage |
| 🇬🇧 | United Kingdom | Great coverage, GDPR limits WHOIS |
| 🇦🇺 | Australia | Excellent data, high email hit rate |
| 🇨🇦 | Canada | Good OSM data, some CASL considerations |
| 🇮🇳 | India | Large opportunity, good WHOIS data |

**Excluded:** All Muslim-majority countries (43 countries) — see `backend/tools/country_config.py`

---

## CSV Output Fields

| Field | Description |
|---|---|
| `business_name` | Full business name |
| `country` / `city` | Location |
| `category` | cafe / restaurant / bar / pub |
| `website` | Website URL (or empty) |
| `has_website` | TRUE/FALSE |
| `opportunity_score` | 0–100 (higher = better opportunity) |
| `performance_score` | PageSpeed score 0–100 |
| `design_score` | AI design rating 1–10 |
| `seo_score` | SEO score 0–100 |
| `has_ssl` | TRUE/FALSE |
| `cms_detected` | WordPress, Wix, Squarespace, etc. |
| `main_issues` | Semicolon-separated specific issues |
| `owner_name` | Extracted owner/founder name |
| `owner_email` | Verified owner email |
| `email_confidence` | 0–100% confidence score |
| `phone` | Phone number if available |
| `address` | Street address |
| `pitch_angle` | AI-generated personalized pitch |
| `run_date` | Date of this pipeline run |

---

## Free API Quotas

| Service | Free Quota | Used For |
|---|---|---|
| OpenStreetMap/Overpass | Unlimited | Business discovery |
| Google PageSpeed Insights | 25,000/day | Performance scoring |
| Gemini 2.0 Flash | 1,500/day | Design scoring (Vision) |
| python-whois | Unlimited | WHOIS email lookup |
| SMTP handshake | Unlimited | Email verification |
| Playwright | Unlimited | Screenshots |

**Monthly cost: $0**

---

## Legal & Ethics

- ✅ All data sources are publicly available
- ✅ WHOIS queries are legal
- ✅ Website scraping of public pages is legal (ToS may vary)
- ✅ SMTP handshake verification (no email is sent — only a connection test)
- ✅ B2B cold outreach is legal in US, UK, AU (CAN-SPAM / UK PECR compliant)
- ⚠️ Canada: CASL requires implicit consent — add context in your outreach
- ⚠️ EU: GDPR applies — ensure legitimate interest basis is documented

---

## Project Structure

```
getProject_tool/
├── backend/
│   ├── agents/          # LangGraph agents (orchestrator, discovery, audit, contact, verify, report)
│   ├── tools/           # Individual capability tools
│   ├── models/          # Pydantic data models
│   ├── database/        # SQLite manager
│   ├── api/             # FastAPI REST server
│   ├── config.py        # Configuration
│   └── pipeline.py      # CLI entry point
├── frontend/            # React + Vite dashboard
├── exports/             # Generated CSV files land here
├── data/                # SQLite database
├── .env.example         # API key template
└── requirements.txt
```

---

## Troubleshooting

**"No businesses found in city"**
→ Try a larger city or different country. Some smaller cities have limited OSM data.

**"PageSpeed scores are None"**
→ Add `PAGESPEED_API_KEY` to `.env`. Free key from Google Cloud Console.

**"Design scores are all 5/10"**
→ Add `GEMINI_API_KEY` to `.env`. Free key from Google AI Studio.

**"Email column is empty"**
→ Normal for some businesses. WHOIS privacy protection is common in EU/UK. Try US/AU/IN cities for better email hit rates.

**Playwright errors**
→ Run `playwright install chromium` to install the browser binary.

---

## Built With

- **LangGraph** — Stateful multi-agent orchestration
- **Google Gemini Flash** — AI design scoring (Vision API)
- **OpenStreetMap/Overpass** — Free global business data
- **Google PageSpeed Insights** — Free performance API
- **FastAPI** — Backend REST API
- **React + Vite** — Frontend dashboard
- **SQLite** — Deduplication database
- **Playwright** — Headless browser screenshots
- **BeautifulSoup4** — HTML parsing
- **python-whois** — WHOIS lookups
- **dnspython** — DNS/MX verification
