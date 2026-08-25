# Fi India 2026 Exhibitor Directory Scraper

Scraper for extracting the complete exhibitor directory from [Fi India 2026](https://exhibitors.figlobal.com/fii26/).

## 1. Scraping Strategy & Discovery

### Discovery (Step 1)
The target platform (Informa Markets exhibitor platform) is a JavaScript-rendered Single Page Application.
During Step 1 discovery (see `discover_api.py` and `api_discovery_log.json`), network request interception revealed that the complete list of 301 exhibitors is provided via a direct JSON search API endpoint:
```
https://exhibitors.figlobal.com/live/search/search_exhibition46json.jsp?site=47&eventid=609&types=all
```

### Two-Phase Scrape Strategy (Step 2 & Step 3)
1. **Directory Index Retrieval:** Fetch all 301 exhibitor entries from the JSON search API.
2. **HTML Fragment & Profile Enrichment:**
   - For each exhibitor ID, the HTML summary card fragment is located at:
     `https://exhibitors.figlobal.com/net/company/{p1}/{p2}/{p3}/result{id}-609.html`
     *(where p1, p2, p3 are zero-padded 2-digit splits of the ID)*.
   - From the fragment HTML: extracts `company_name`, `booth_numbers`, `country`, `company_description`, `logo_urls`, and `exhibitor_detail_page_url`.
   - From the detailed profile page (`/47/company/{p1}/{p2}/{p3}/exhibitor{id}-609.html`): extracts `company_website_url` and categorizes social/other links (`LinkedIn`, `Facebook`, `Twitter/X`, `YouTube`, `Other Link`).

### Session & Anti-Blocking (Step 5)
Playwright is used to initialize the browser session and context, ensuring session cookies are sent with requests to avoid `403 Forbidden` responses. Concurrent requests are throttled using an `asyncio.Semaphore(15)` and exponential backoff retries.

---

## 2. Deliverables & Output Files

- `scraper.py`: Main Python scraper script.
- `discover_api.py`: Discovery script used to log XHR/fetch traffic.
- `validate_output.py`: Output validation script checking row counts, fields, and schema.
- `api_discovery_log.json`: Raw network discovery log from Step 1.
- `exhibitors_fii26.json`: Complete extracted dataset in structured nested JSON format.
- `exhibitors_fii26.csv`: Complete extracted dataset in flat CSV format.

---

## 3. How to Run

### Install Dependencies
```bash
pip install playwright
npx playwright install chromium
```

### Execute Scraper
```bash
python3 scraper.py
```

### Validate Outputs
```bash
python3 validate_output.py
```

---

## 4. Field Mapping

| Field | Description | Source |
|---|---|---|
| `exhibitor_id` | Unique ID of exhibitor | JSON Search API |
| `company_name` | Name of exhibitor / company | Summary Fragment `<h4>` |
| `booth_numbers` | List of stand/booth numbers | Summary Fragment `<span class="stand">` |
| `country` | Country of exhibitor | Summary Fragment `<span class="country">` |
| `region` | Region (blank, platform doesn't separate) | Derived / Blank |
| `company_description` | Full company description text | Summary Fragment `<p>` |
| `company_website_url` | Primary official website URL | Detail Profile HTML |
| `other_links` | Social media & catalog links | Detail Profile HTML |
| `logo_urls` | Logo image URLs | Summary Fragment `<img>` |
| `exhibitor_detail_page_url` | Full profile URL on IngredientsNetwork | Summary Fragment `<a>` |
