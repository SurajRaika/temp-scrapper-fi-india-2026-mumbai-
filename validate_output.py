import json
import csv
import sys

def validate():
    print("--- Starting Validation ---")

    # Validate JSON
    with open("exhibitors_fii26.json", "r", encoding="utf-8") as f:
        json_data = json.load(f)

    print(f"JSON record count: {len(json_data)}")
    assert len(json_data) == 301, f"Expected 301 records, got {len(json_data)}"

    # Validate CSV
    with open("exhibitors_fii26.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        csv_rows = list(reader)

    print(f"CSV row count: {len(csv_rows)}")
    assert len(csv_rows) == 301, f"Expected 301 rows, got {len(csv_rows)}"

    # Validate schema fields
    required_keys = [
        "exhibitor_id", "company_name", "booth_numbers", "country",
        "region", "company_description", "company_website_url",
        "other_links", "logo_urls", "exhibitor_detail_page_url"
    ]

    for entry in json_data:
        for k in required_keys:
            assert k in entry, f"Missing key {k} in JSON entry"

    for row in csv_rows:
        for k in required_keys:
            assert k in row, f"Missing column {k} in CSV row"

    # Inspect sample records with rich data
    sample_with_website = next((e for e in json_data if e["company_website_url"]), None)
    if sample_with_website:
        print("\nSample Exhibitor with Website:")
        print(json.dumps(sample_with_website, indent=2))

    sample_with_social = next((e for e in json_data if e["other_links"]), None)
    if sample_with_social:
        print("\nSample Exhibitor with Social Links:")
        print(json.dumps(sample_with_social, indent=2))

    print("\nALL VALIDATIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    validate()
