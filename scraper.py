#!/usr/bin/env python3
"""
Fi India 2026 (fii26) Exhibitor Directory Scraper

STRATEGY:
- Discovery identified that the SPA exhibitor directory fetches all exhibitors via a JSON API:
  https://exhibitors.figlobal.com/live/search/search_exhibition46json.jsp?site=47&eventid=609&types=all
- The JSON contains array of 300+ exhibitor entries with unique `id`s.
- For each exhibitor ID, the HTML summary card fragment is available at:
  https://exhibitors.figlobal.com/net/company/{p1}/{p2}/{p3}/result{id}-609.html
  (where p1, p2, p3 are zero-padded 2-digit splits of the ID).
- From the fragment HTML: exhibitor name, booth number(s), country, description, logo URL, and detail page URL.
- From the detail profile page HTML: company website URL and social media/catalog links.

OUTPUT:
- exhibitors_fii26.json (nested structured data)
- exhibitors_fii26.csv (flat CSV format)
"""

import asyncio
import json
import csv
import time
import re
from html import unescape
from playwright.async_api import async_playwright

SEARCH_API_URL = "https://exhibitors.figlobal.com/live/search/search_exhibition46json.jsp?site=47&eventid=609&types=all"
BASE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json,*/*;q=0.8",
}

async def fetch_url_with_context(context, url, retries=3, delay=1.0):
    """Fetch URL using Playwright APIRequestContext with retries."""
    for attempt in range(retries):
        try:
            resp = await context.request.get(url, headers=BASE_HEADERS, timeout=15000)
            if resp.status == 200:
                return await resp.text()
        except Exception as e:
            if attempt == retries - 1:
                print(f"Failed to fetch {url}: {e}")
                return None
            await asyncio.sleep(delay * (2 ** attempt))

def clean_text(text):
    """Clean HTML tags, replace breaks with space/newline, and strip whitespace."""
    if not text:
        return ""
    text = re.sub(r'<br\s*/?>', ' ', text, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text

async def parse_exhibitor(context, semaphore, item):
    """Fetch fragment and detail page HTML and parse exhibitor details."""
    cid = item.get("id")
    if not cid:
        return None

    async with semaphore:
        sid = str(cid).zfill(6)
        p1, p2, p3 = sid[0:2], sid[2:4], sid[4:6]
        frag_url = f"https://exhibitors.figlobal.com/net/company/{p1}/{p2}/{p3}/result{cid}-609.html"

        frag_html = await fetch_url_with_context(context, frag_url)
    if not frag_html:
        return {
            "exhibitor_id": cid,
            "company_name": item.get("name", ""),
            "booth_numbers": [],
            "country": "",
            "region": "",
            "company_description": "",
            "company_website_url": "",
            "other_links": [],
            "logo_urls": [],
            "exhibitor_detail_page_url": ""
        }

    # Company name from <h4> or item["name"]
    name_m = re.search(r'<h4>(.*?)</h4>', frag_html, re.DOTALL)
    company_name = clean_text(name_m.group(1)) if name_m else clean_text(item.get("name", ""))

    # Booth numbers (can be multiple <span class="stand">)
    stands = re.findall(r'<span class=[\"\']stand[\"\']>(.*?)</span>', frag_html, re.DOTALL)
    booths = [clean_text(s) for s in stands if clean_text(s)]

    # Country
    country_m = re.search(r'<span class=[\"\']country[\"\']>(.*?)</span>', frag_html, re.DOTALL)
    country = clean_text(country_m.group(1)) if country_m else ""

    # Logo URL
    logo_m = re.search(r'<div class=[\"\']img-holder[\"\']>\s*<img src=[\"\']([^\"\']+)[\"\']', frag_html, re.DOTALL)
    logo_urls = [logo_m.group(1)] if logo_m else []

    # Exhibitor detail page URL
    prof_m = re.search(r'href=[\"\'](https://www\.ingredientsnetwork\.com/[^\"\']+exhibitor[^\"\']+)[\"\']', frag_html)
    detail_page_url = prof_m.group(1) if prof_m else ""

    # Description from fragment <p>...</p>
    p_m = re.search(r'<p>(.*?)</p>', frag_html, re.DOTALL)
    description = clean_text(p_m.group(1)) if p_m else ""

    # Region: platform does not provide region separation in filter/cards
    region = ""

    # Fetch detail profile page for website & social links
    website_url = ""
    other_links = []

    if detail_page_url:
        prof_html = await fetch_url_with_context(context, detail_page_url)
        if prof_html:
            all_hrefs = re.findall(r'href=[\"\']([^\"\']+)[\"\']', prof_html)
            social_domains = {
                'linkedin': 'LinkedIn',
                'facebook': 'Facebook',
                'twitter': 'Twitter',
                'x.com': 'Twitter/X',
                'youtube': 'YouTube',
                'instagram': 'Instagram',
                'pinterest': 'Pinterest'
            }

            seen_urls = set()
            for href in all_hrefs:
                href_clean = unescape(href).strip()
                if not href_clean.startswith(('http://', 'https://')):
                    continue
                if href_clean in seen_urls:
                    continue
                seen_urls.add(href_clean)

                # Match social media domains
                matched_social = None
                for dom, label in social_domains.items():
                    if dom in href_clean.lower():
                        matched_social = label
                        break

                if matched_social:
                    other_links.append({'type': matched_social, 'url': href_clean})
                elif not any(ignored in href_clean.lower() for ignored in [
                    'ingredientsnetwork.com', 'informamarkets.com', 'informa.com',
                    'googleapis.com', 'cloudflare.com', 'googletagmanager.com',
                    'figlobal.com', 'w3.org', 'schema.org'
                ]):
                    if 'blog' in href_clean.lower() or 'catalog' in href_clean.lower() or href_clean.endswith('.pdf'):
                        other_links.append({'type': 'Other Link', 'url': href_clean})
                    elif not website_url:
                        website_url = href_clean
                    else:
                        other_links.append({'type': 'Other Link', 'url': href_clean})

    return {
        "exhibitor_id": cid,
        "company_name": company_name,
        "booth_numbers": booths,
        "country": country,
        "region": region,
        "company_description": description,
        "company_website_url": website_url,
        "other_links": other_links,
        "logo_urls": logo_urls,
        "exhibitor_detail_page_url": detail_page_url
    }

async def scrape_all_exhibitors_async():
    async with async_playwright() as p:
        print("Launching Playwright browser session...")
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=BASE_HEADERS["User-Agent"])
        page = await context.new_page()

        print("Navigating to target domain to establish session...")
        await page.goto("https://exhibitors.figlobal.com/fii26/", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)

        print("Step 1: Fetching exhibitor list from API...")
        raw_api_response = await fetch_url_with_context(context, SEARCH_API_URL)
        if not raw_api_response:
            raise RuntimeError("Failed to retrieve exhibitor directory from API.")

        data = json.loads(raw_api_response)
        results = data.get("results", [])
        print(f"Total exhibitors returned by API: {len(results)}")

        exhibitors_data = []
        semaphore = asyncio.Semaphore(15)

        print("Step 2: Scrape detail fragments & profile pages concurrently...")
        tasks = [parse_exhibitor(context, semaphore, item) for item in results]

        completed_count = 0
        for coro in asyncio.as_completed(tasks):
            exhibitor = await coro
            if exhibitor:
                exhibitors_data.append(exhibitor)
            completed_count += 1
            if completed_count % 50 == 0 or completed_count == len(results):
                print(f"Processed {completed_count}/{len(results)} exhibitors...")

        await browser.close()
        return exhibitors_data

def scrape_all_exhibitors():
    exhibitors_data = asyncio.run(scrape_all_exhibitors_async())

    # Sort by company_name for clean output
    exhibitors_data.sort(key=lambda x: x["company_name"].lower())

    # Save JSON Output
    print("\nSaving JSON output to exhibitors_fii26.json...")
    with open("exhibitors_fii26.json", "w", encoding="utf-8") as f:
        json.dump(exhibitors_data, f, indent=2, ensure_ascii=False)

    # Save CSV Output
    print("Saving CSV output to exhibitors_fii26.csv...")
    fieldnames = [
        "exhibitor_id",
        "company_name",
        "booth_numbers",
        "country",
        "region",
        "company_description",
        "company_website_url",
        "other_links",
        "logo_urls",
        "exhibitor_detail_page_url"
    ]

    with open("exhibitors_fii26.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for exh in exhibitors_data:
            row = {
                "exhibitor_id": exh["exhibitor_id"],
                "company_name": exh["company_name"],
                "booth_numbers": " | ".join(exh["booth_numbers"]),
                "country": exh["country"],
                "region": exh["region"],
                "company_description": exh["company_description"],
                "company_website_url": exh["company_website_url"],
                "other_links": " | ".join([f"{link['type']}: {link['url']}" for link in exh["other_links"]]),
                "logo_urls": " | ".join(exh["logo_urls"]),
                "exhibitor_detail_page_url": exh["exhibitor_detail_page_url"]
            }
            writer.writerow(row)

    # Print Sanity Check / Summary Statistics
    total_scraped = len(exhibitors_data)
    missing_website = sum(1 for e in exhibitors_data if not e["company_website_url"])
    missing_desc = sum(1 for e in exhibitors_data if not e["company_description"])
    missing_booths = sum(1 for e in exhibitors_data if not e["booth_numbers"])

    print("\n================ SCRAPING SUMMARY ================")
    print(f"Total exhibitors scraped:       {total_scraped}")
    print(f"Exhibitors missing website:     {missing_website} ({missing_website/total_scraped*100:.1f}%)")
    print(f"Exhibitors missing description: {missing_desc} ({missing_desc/total_scraped*100:.1f}%)")
    print(f"Exhibitors missing booth:       {missing_booths} ({missing_booths/total_scraped*100:.1f}%)")
    print("==================================================")

if __name__ == "__main__":
    scrape_all_exhibitors()
