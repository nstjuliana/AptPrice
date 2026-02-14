# 🏠 AptPrice — Apartment Price Scraper & Comparator

Scrapes real-time apartment pricing data from **Two Lakes Edge** and **One Lakes Edge** using the SightMap API. No browser automation (Playwright/Selenium) needed — just pure HTTP API calls.

## How It Works

Both apartment communities use [SightMap](https://sightmap.com) to power their interactive floor plan widgets. SightMap exposes a public JSON API that returns all available units with pricing, square footage, availability dates, and floor plan details. This script calls those APIs directly.

### Data Sources

| Property | Website | SightMap API |
|---|---|---|
| Two Lakes Edge | [twolakesedge.com/residences](https://twolakesedge.com/residences/) | `sightmap.com/app/api/v1/1ywymd4gwq0/sightmaps/109010` |
| One Lakes Edge | [onelakesedge.com/floorplans](https://onelakesedge.com/floorplans/) | `sightmap.com/app/api/v1/gow32y9yp2m/sightmaps/109027` |

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install requests
```

## Usage

```bash
# Full comparison report
python scrape.py

# Detailed unit-by-unit listings
python scrape.py --details

# Filter by bedroom count
python scrape.py --beds 1
python scrape.py --beds 2

# Only currently available units
python scrape.py --available-now

# Export to CSV
python scrape.py --csv

# Export as JSON (to stdout)
python scrape.py --json

# Combine filters
python scrape.py --beds 1 --available-now --details
```

## Output Examples

### Summary Report
Shows per-property stats (price range, average, median) with breakdown by bedroom count.

### Comparison
Side-by-side comparison of price-per-square-foot by bedroom count, with 🏆 marking the best value.

### Key Insights
Auto-generated insights like:
> *1BR: One Lakes Edge is $209/mo cheaper on average ($0.50/sqft difference)*

### CSV Export
Exports all unit data to `apartment_prices.csv` with columns:
`property, unit, floor, floor_plan, bedrooms, bathrooms, sqft, price, price_per_sqft, available_on, available_now, lease_term, specials`

## Adding More Properties

To add another SightMap-powered property, find the SightMap embed ID in the website's source code (look for `sightmap.com/embed/XXXX`), then add it to the `PROPERTIES` dict in `scrape.py`:

```python
PROPERTIES["New Property"] = {
    "sightmap_api": "https://sightmap.com/app/api/v1/ASSET_KEY/sightmaps/SIGHTMAP_ID",
    "website": "https://example.com/floorplans/",
    "embed_id": "XXXX",
}
```

To find the API URL, visit `https://sightmap.com/embed/XXXX` and look at the `window.__APP_CONFIG__` variable in the page source — it contains the `href` for the API.
