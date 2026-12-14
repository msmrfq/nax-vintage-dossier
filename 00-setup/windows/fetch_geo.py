#!/usr/bin/env python3
"""
Portable geo-data fetcher (cross-platform replacement for fetch_geo.sh + fetch_basemap.sh).

Usage:
  python 00-setup/windows/fetch_geo.py [--maps 01-assets/maps] [--hist-year 1938]

Downloads (idempotent - skips files already present):
  - Natural Earth modern borders (public domain):
      ne_50m_land.geojson, ne_50m_admin_0_countries.geojson, ne_10m_admin_0_countries.geojson
  - Historical basemap for --hist-year (closest available year), from
    github.com/aourednik/historical-basemaps (credit in video description - CC BY 4.0).

Exit code 0 even when the historical basemap fails (it is optional); exits 1 only if
a Natural Earth file cannot be fetched and no cached copy exists.
"""
import argparse
import os
import sys
import urllib.request

NE_BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson"
NE_FILES = [
    "ne_50m_land.geojson",
    "ne_50m_admin_0_countries.geojson",
    "ne_10m_admin_0_countries.geojson",
]
HIST_YEARS = [1700, 1783, 1800, 1815, 1880, 1900, 1914, 1920, 1930, 1938, 1945, 1960, 1994, 2000, 2010]
HIST_BASE = "https://raw.githubusercontent.com/aourednik/historical-basemaps/master/geojson"


def download(url: str, dest: str, timeout: int = 180) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "VintageDossier/2.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as f:
            f.write(resp.read())
        return os.path.getsize(dest) > 1000
    except Exception as e:
        print(f"  download failed: {url} ({e})", file=sys.stderr)
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps", default="01-assets/maps", help="output directory (default: 01-assets/maps)")
    ap.add_argument("--hist-year", type=int, default=None, help="optional historical basemap year")
    args = ap.parse_args()

    os.makedirs(args.maps, exist_ok=True)
    fatal = False

    print("Natural Earth (public domain) modern borders:")
    for name in NE_FILES:
        dest = os.path.join(args.maps, name)
        if os.path.isfile(dest) and os.path.getsize(dest) > 1000:
            print(f"  cached  {name}")
            continue
        print(f"  fetch   {name} ...")
        if download(f"{NE_BASE}/{name}", dest):
            print(f"  ok      {name}")
        else:
            print(f"  FAILED  {name} -> globe/charts need another source", file=sys.stderr)
            fatal = True

    if args.hist_year is not None:
        best = max((y for y in HIST_YEARS if y <= args.hist_year), default=HIST_YEARS[0])
        dest = os.path.join(args.maps, f"world_{best}.geojson")
        if os.path.isfile(dest) and os.path.getsize(dest) > 1000:
            print(f"Historical basemap: cached world_{best}.geojson (requested {args.hist_year})")
        else:
            print(f"Historical basemap: requesting {args.hist_year} -> closest year {best} ...")
            if download(f"{HIST_BASE}/world_{best}.geojson", dest, timeout=60):
                print(f"  ok      world_{best}.geojson (credit aourednik/historical-basemaps, CC BY 4.0)")
            else:
                print("  WARN    historical basemap host unreachable (optional, continuing)", file=sys.stderr)

    return 1 if fatal else 0


if __name__ == "__main__":
    sys.exit(main())
