import asyncio
import json
import re
from playwright.async_api import async_playwright

async def run_discovery():
    network_log = []
    exhibitor_json_samples = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        async def handle_response(response):
            try:
                request = response.request
                resource_type = request.resource_type

                # Capture XHR, fetch, and JSON responses
                if resource_type in ["xhr", "fetch"] or "json" in response.headers.get("content-type", "") or "jsp" in request.url:
                    body_text = ""
                    try:
                        body_text = await response.text()
                    except Exception as e:
                        body_text = f"<Could not retrieve body: {e}>"

                    log_entry = {
                        "url": response.url,
                        "method": request.method,
                        "status": response.status,
                        "resource_type": resource_type,
                        "headers": dict(response.headers),
                        "response_body": body_text[:5000]  # Store up to 5KB per response
                    }
                    network_log.append(log_entry)

                    if "search_exhibition46json.jsp" in response.url:
                        exhibitor_json_samples.append({
                            "url": response.url,
                            "body_sample": body_text[:2000]
                        })
            except Exception as e:
                pass

        page.on("response", handle_response)

        print("Navigating to https://exhibitors.figlobal.com/fii26/ ...")
        await page.goto("https://exhibitors.figlobal.com/fii26/", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(5000)

        # Log total recorded XHR/fetch requests
        print(f"Captured {len(network_log)} network requests.")

        with open("api_discovery_log.json", "w", encoding="utf-8") as f:
            json.dump(network_log, f, indent=2, ensure_ascii=False)
        print("Saved raw network log to api_discovery_log.json")

        if exhibitor_json_samples:
            print("\n--- IDENTIFIED EXHIBITOR JSON DIRECTORY API ---")
            print("URL:", exhibitor_json_samples[0]["url"])
            print("Response Sample:\n", exhibitor_json_samples[0]["body_sample"][:1000])

        await browser.close()

if __name__ == "__main__":
    asyncio.run(run_discovery())
