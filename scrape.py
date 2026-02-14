#!/usr/bin/env python3
"""
Apartment Price Scraper & Comparator
=====================================
Scrapes real-time apartment pricing data from Two Lakes Edge and One Lakes Edge
via the SightMap API (no browser automation needed).

Usage:
    python scrape.py                  # Full comparison report
    python scrape.py --json           # Output raw JSON
    python scrape.py --csv            # Export to CSV
    python scrape.py --beds 1         # Filter by bedroom count
    python scrape.py --beds 2         # Filter by 2-bed units
    python scrape.py --available-now  # Only show currently available units
"""

import argparse
import csv
import json
import sys
from datetime import datetime, date
from io import StringIO
from typing import Optional

try:
    import requests
except ImportError:
    print("ERROR: 'requests' library required. Install with: pip install requests")
    sys.exit(1)


# ─── Configuration ────────────────────────────────────────────────────────────

PROPERTIES = {
    "Two Lakes Edge": {
        "sightmap_api": "https://sightmap.com/app/api/v1/1ywymd4gwq0/sightmaps/109010",
        "website": "https://twolakesedge.com/residences/",
        "embed_id": "10pdqkmyw2z",
    },
    "One Lakes Edge": {
        "sightmap_api": "https://sightmap.com/app/api/v1/gow32y9yp2m/sightmaps/109027",
        "website": "https://onelakesedge.com/floorplans/",
        "embed_id": "9zw4z63lv87",
    },
    "Millennium River Oaks": {
        "sightmap_api": "https://sightmap.com/app/api/v1/8epmlz40v6d/sightmaps/84656",
        "website": "https://millenniumriveroaks.com/floorplans/",
        "embed_id": "x1p8842kpd6",
    },
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json",
    "Referer": "https://sightmap.com/",
}


# ─── Data Models ──────────────────────────────────────────────────────────────

class Unit:
    """Represents a single apartment unit."""

    def __init__(self, raw: dict, floor_plan_map: dict, floor_map: dict, property_name: str):
        self.property_name = property_name
        self.unit_number = raw.get("unit_number", "N/A")
        self.price = raw.get("price", 0)
        self.display_price = raw.get("display_price", "N/A")
        self.area = raw.get("area", 0)
        self.display_area = raw.get("display_area", "N/A")
        self.available_on = raw.get("available_on", "N/A")
        self.display_available = raw.get("display_available_on", "N/A")
        self.lease_term = raw.get("display_lease_term", "N/A")
        self.specials = raw.get("specials_description")

        # Resolve floor plan details
        fp_id = raw.get("floor_plan_id")
        fp = floor_plan_map.get(fp_id, {})
        fp_name = fp.get("filter_label") or fp.get("name", "N/A")
        # Some names are JSON-encoded strings (Two Lakes Edge quirk)
        if isinstance(fp_name, str) and fp_name.startswith("{"):
            try:
                fp_name = json.loads(fp_name).get("name", fp_name)
            except (json.JSONDecodeError, AttributeError):
                pass
        self.floor_plan = fp_name
        self.bedrooms = fp.get("bedroom_count", 0)
        self.bathrooms = fp.get("bathroom_count", 0)
        self.bedroom_label = fp.get("bedroom_label", "N/A")
        self.bathroom_label = fp.get("bathroom_label", "N/A")

        # Resolve floor
        floor_id = raw.get("floor_id")
        fl = floor_map.get(floor_id, {})
        self.floor = fl.get("filter_short_label", "N/A")

    @property
    def price_per_sqft(self) -> float:
        # Guard against bad data (some units have area=1 or similar bogus values)
        if self.area and self.area >= 100 and self.price:
            return round(self.price / self.area, 2)
        return 0.0

    @property
    def is_available_now(self) -> bool:
        if not self.available_on or self.available_on == "N/A":
            return False
        try:
            avail_date = datetime.strptime(self.available_on, "%Y-%m-%d").date()
            return avail_date <= date.today()
        except ValueError:
            return False

    def to_dict(self) -> dict:
        return {
            "property": self.property_name,
            "unit": self.unit_number,
            "floor": self.floor,
            "floor_plan": self.floor_plan,
            "bedrooms": self.bedrooms,
            "bathrooms": self.bathrooms,
            "sqft": self.area,
            "price": self.price,
            "price_per_sqft": self.price_per_sqft,
            "available_on": self.available_on,
            "available_now": self.is_available_now,
            "lease_term": self.lease_term,
            "specials": self.specials,
        }


# ─── Scraper ──────────────────────────────────────────────────────────────────

def fetch_property_data(name: str, config: dict) -> list[Unit]:
    """Fetch all available units for a property from the SightMap API."""
    print(f"  ↳ Fetching {name}...", end=" ", flush=True)

    try:
        resp = requests.get(config["sightmap_api"], headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"ERROR: {e}")
        return []

    data = resp.json().get("data", {})

    # Build lookup maps
    floor_plan_map = {fp["id"]: fp for fp in data.get("floor_plans", [])}
    floor_map = {fl["id"]: fl for fl in data.get("floors", [])}

    # Parse units
    raw_units = data.get("units", [])
    units = [Unit(u, floor_plan_map, floor_map, name) for u in raw_units]

    print(f"found {len(units)} available units")
    return units


def scrape_all() -> dict[str, list[Unit]]:
    """Scrape all configured properties."""
    print(f"\n🏠 Apartment Price Scraper — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    results = {}
    for name, config in PROPERTIES.items():
        results[name] = fetch_property_data(name, config)

    return results


# ─── Reporting ────────────────────────────────────────────────────────────────

def filter_units(units: list[Unit], beds: Optional[int] = None, available_now: bool = False) -> list[Unit]:
    """Filter units by criteria."""
    filtered = units
    if beds is not None:
        filtered = [u for u in filtered if u.bedrooms == beds]
    if available_now:
        filtered = [u for u in filtered if u.is_available_now]
    return filtered


def print_property_summary(name: str, units: list[Unit]):
    """Print a summary for a single property."""
    if not units:
        print(f"\n  No units found for {name}")
        return

    print(f"\n{'─' * 60}")
    print(f"  📍 {name}")
    print(f"{'─' * 60}")

    prices = [u.price for u in units if u.price > 0]
    areas = [u.area for u in units if u.area > 0]

    print(f"  Total available units: {len(units)}")
    if prices:
        print(f"  Price range:           ${min(prices):,.0f} – ${max(prices):,.0f}")
        print(f"  Average price:         ${sum(prices)/len(prices):,.0f}")
        print(f"  Median price:          ${sorted(prices)[len(prices)//2]:,.0f}")
    if areas:
        print(f"  Sqft range:            {min(areas):,} – {max(areas):,} sq ft")

    # Breakdown by bedroom count
    bed_counts = sorted(set(u.bedrooms for u in units))
    print(f"\n  {'Beds':<6} {'Count':<7} {'Min $':<10} {'Max $':<10} {'Avg $':<10} {'Avg $/sqft':<10}")
    print(f"  {'─'*53}")
    for beds in bed_counts:
        bed_units = [u for u in units if u.bedrooms == beds]
        bed_prices = [u.price for u in bed_units if u.price > 0]
        bed_ppsf = [u.price_per_sqft for u in bed_units if u.price_per_sqft > 0]
        if bed_prices:
            print(
                f"  {beds:<6} {len(bed_units):<7} "
                f"${min(bed_prices):<9,.0f} ${max(bed_prices):<9,.0f} "
                f"${sum(bed_prices)/len(bed_prices):<9,.0f} "
                f"${sum(bed_ppsf)/len(bed_ppsf):<9.2f}"
            )


def print_unit_table(units: list[Unit], title: str = ""):
    """Print a detailed unit table."""
    if not units:
        return

    if title:
        print(f"\n  {title}")

    header = f"  {'Unit':<7} {'Floor':<6} {'Plan':<8} {'Bed/Bath':<10} {'Sqft':<7} {'Price':<11} {'$/sqft':<8} {'Available':<15}"
    print(f"\n{header}")
    print(f"  {'─' * len(header)}")

    for u in sorted(units, key=lambda x: x.price):
        bed_bath = f"{u.bedrooms}bd/{u.bathrooms}ba"
        print(
            f"  {u.unit_number:<7} {u.floor:<6} {u.floor_plan:<8} {bed_bath:<10} "
            f"{u.area:<7,} ${u.price:<10,} ${u.price_per_sqft:<7.2f} {u.display_available:<15}"
        )


def print_comparison(all_data: dict[str, list[Unit]], beds: Optional[int] = None):
    """Print side-by-side comparison between properties."""
    print(f"\n{'═' * 60}")
    print(f"  📊 COMPARISON: Price per Square Foot by Bedroom Count")
    print(f"{'═' * 60}")

    # Gather all bed counts
    all_beds = set()
    for units in all_data.values():
        for u in units:
            all_beds.add(u.bedrooms)

    if beds is not None:
        all_beds = {beds}

    for bed_count in sorted(all_beds):
        print(f"\n  ── {bed_count} Bedroom{'s' if bed_count != 1 else ''} ──")
        print(f"  {'Property':<20} {'Units':<7} {'Avg Price':<12} {'Avg $/sqft':<12} {'Min':<10} {'Max':<10}")
        print(f"  {'─' * 71}")

        rows = []
        for name, units in all_data.items():
            bed_units = [u for u in units if u.bedrooms == bed_count]
            if not bed_units:
                continue
            prices = [u.price for u in bed_units if u.price > 0]
            ppsf = [u.price_per_sqft for u in bed_units if u.price_per_sqft > 0]
            if prices and ppsf:
                avg_price = sum(prices) / len(prices)
                avg_ppsf = sum(ppsf) / len(ppsf)
                rows.append((name, len(bed_units), avg_price, avg_ppsf, min(prices), max(prices)))

        # Sort by avg_ppsf to highlight the better deal
        rows.sort(key=lambda r: r[3])
        for i, (name, count, avg_p, avg_pp, min_p, max_p) in enumerate(rows):
            marker = " 🏆" if i == 0 and len(rows) > 1 else ""
            print(
                f"  {name:<20} {count:<7} ${avg_p:<11,.0f} ${avg_pp:<11.2f} ${min_p:<9,} ${max_p:<9,}{marker}"
            )

    # Overall value comparison
    print(f"\n{'═' * 60}")
    print(f"  💡 KEY INSIGHTS")
    print(f"{'═' * 60}")

    for bed_count in sorted(all_beds):
        data_by_prop = {}
        for name, units in all_data.items():
            bed_units = [u for u in units if u.bedrooms == bed_count]
            prices = [u.price for u in bed_units if u.price > 0]
            ppsf = [u.price_per_sqft for u in bed_units if u.price_per_sqft > 0]
            if prices and ppsf:
                data_by_prop[name] = {
                    "avg_price": sum(prices) / len(prices),
                    "avg_ppsf": sum(ppsf) / len(ppsf),
                    "min_price": min(prices),
                    "count": len(bed_units),
                }

        if len(data_by_prop) >= 2:
            names = list(data_by_prop.keys())
            d0, d1 = data_by_prop[names[0]], data_by_prop[names[1]]
            price_diff = d0["avg_price"] - d1["avg_price"]
            ppsf_diff = d0["avg_ppsf"] - d1["avg_ppsf"]

            cheaper = names[0] if price_diff < 0 else names[1]
            print(
                f"\n  {bed_count}BR: {cheaper} is ${abs(price_diff):,.0f}/mo cheaper on average "
                f"(${abs(ppsf_diff):.2f}/sqft difference)"
            )


def export_csv(all_data: dict[str, list[Unit]], filename: str = "apartment_prices.csv"):
    """Export all data to CSV."""
    all_units = []
    for units in all_data.values():
        all_units.extend(units)

    if not all_units:
        print("No data to export.")
        return

    fieldnames = list(all_units[0].to_dict().keys())

    with open(filename, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for u in sorted(all_units, key=lambda x: (x.property_name, x.price)):
            writer.writerow(u.to_dict())

    print(f"\n✅ Exported {len(all_units)} units to {filename}")


def export_json(all_data: dict[str, list[Unit]]):
    """Export all data as JSON to stdout."""
    output = {
        "scraped_at": datetime.now().isoformat(),
        "properties": {}
    }
    for name, units in all_data.items():
        output["properties"][name] = {
            "unit_count": len(units),
            "units": [u.to_dict() for u in sorted(units, key=lambda x: x.price)],
        }
    print(json.dumps(output, indent=2))


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Scrape & compare apartment pricing data")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    parser.add_argument("--csv", action="store_true", help="Export to CSV file")
    parser.add_argument("--beds", type=int, choices=[1, 2, 3], help="Filter by bedroom count")
    parser.add_argument("--available-now", action="store_true", help="Only show currently available units")
    parser.add_argument("--details", action="store_true", help="Show detailed unit listings")
    args = parser.parse_args()

    # Scrape
    all_data = scrape_all()

    # Filter
    if args.beds is not None or args.available_now:
        all_data = {
            name: filter_units(units, beds=args.beds, available_now=args.available_now)
            for name, units in all_data.items()
        }

    # Output
    if args.json:
        export_json(all_data)
        return

    if args.csv:
        export_csv(all_data)
        return

    # Print summaries
    for name, units in all_data.items():
        print_property_summary(name, units)
        if args.details:
            print_unit_table(units)

    # Print comparison
    print_comparison(all_data, beds=args.beds)

    print(f"\n{'─' * 60}")
    print(f"  Data scraped at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Sources: SightMap API (no browser required)")
    print(f"  Tip: Use --details for full unit listings")
    print(f"       Use --csv to export data")
    print(f"       Use --beds 1|2|3 to filter")
    print(f"{'─' * 60}\n")


if __name__ == "__main__":
    main()
