#!/usr/bin/env python3
"""
Transfers boundaries, required OSM data, and population TIFs
from local OneDrive to Eddie for all countries.

Only transfers the OSM shapefiles needed by extract_all_osm_features,
skipping buildings and other unused files.

After each country transfers successfully, frees up local OneDrive cache.

Run from PowerShell:
    python transfer_to_eddie.py
    python transfer_to_eddie.py --countries angola botswana
    python transfer_to_eddie.py --year 2024
"""

import subprocess
import os
import argparse
from datetime import datetime


ONEDRIVE_BASE = r"C:\Users\Sean O Heir\OneDrive - University of Edinburgh\Documents\research\data"
EDDIE_USER = "s2619019"
EDDIE_HOST = "eddie.ecdf.ed.ac.uk"
EDDIE_BASE = "/exports/eddie/scratch/s2619019/graph_pop/feature_data"

# Only these OSM files are needed by extract_all_osm_features
REQUIRED_OSM_STEMS = [
    "gis_osm_traffic_a_free_1",
    "gis_osm_traffic_free_1",
    "gis_osm_transport_a_free_1",
    "gis_osm_transport_free_1",
    "gis_osm_places_a_free_1",
    "gis_osm_places_free_1",
    "gis_osm_pofw_a_free_1",
    "gis_osm_pofw_free_1",
    "gis_osm_pois_a_free_1",
    "gis_osm_pois_free_1",
    "gis_osm_railways_free_1",
    "gis_osm_roads_free_1",
]
OSM_EXTENSIONS = [".shp", ".dbf", ".shx", ".prj", ".cpg"]

# Country folder name → lowercase ISO for population TIF filename
COUNTRY_ISO = {
    "angola":                    "ago",
    "botswana":                  "bwa",
    "burkinaFaso":               "bfa",
    "cameroon":                  "cmr",
    "cote-divoire":              "civ",
    "democraticRepublicOfCongo": "cod",
    "ethiopia":                  "eth",
    "gambia":                    "gmb",
    "ghana":                     "gha",
    "kenya":                     "ken",
    "liberia":                   "lbr",
    "madagascar":                "mdg",
    "malawi":                    "mwi",
    "mali":                      "mli",
    "mauritania":                "mrt",
    "mozambique":                "moz",
    "namibia":                   "nam",
    "niger":                     "ner",
    "rwanda":                    "rwa",
    "senegal":                   "sen",
    "sierraLeone":               "sle",
    "south-africa":              "zaf",
    "south-sudan":               "ssd",
    "tanzania":                  "tza",
    "togo":                      "tgo",
    "uganda":                    "uga",
    "zambia":                    "zmb",
    "zimbabwe":                  "zwe",
}

COUNTRIES = list(COUNTRY_ISO.keys())


def ssh_mkdir(remote_dir):
    """Create a directory on Eddie via SSH."""
    subprocess.run(
        ["ssh", "-o", "BatchMode=yes",
         f"{EDDIE_USER}@{EDDIE_HOST}",
         f"mkdir -p {remote_dir}"],
        capture_output=True, text=True
    )


def scp_file(local_path, remote_path):
    """Transfer a single file or folder to Eddie via scp."""
    if not os.path.exists(local_path):
        return False, "not found locally"

    cmd = ["scp", "-r", "-o", "BatchMode=yes", local_path, remote_path]
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode == 0:
        return True, None
    else:
        return False, result.stderr.strip()[:200]


def transfer_boundaries(country_local, country_eddie):
    """Transfer the entire boundaries folder."""
    print(f"\n  Boundaries:")
    boundaries_local = os.path.join(country_local, "boundaries")
    boundaries_remote = f"{EDDIE_USER}@{EDDIE_HOST}:{country_eddie}/"

    ok, err = scp_file(boundaries_local, boundaries_remote)
    if ok:
        print(f"    ✓ Done")
    else:
        print(f"    ✗ Failed: {err}")
    return ok


def transfer_osm(country_local, country_eddie, year=2024):
    """Transfer only the required OSM shapefiles."""
    print(f"\n  OSM (required files only):")

    osm_year_local = os.path.join(country_local, "osm", str(year))
    osm_year_eddie = f"{country_eddie}/osm/{year}"

    if not os.path.exists(osm_year_local):
        print(f"    ⚠ OSM directory not found: {osm_year_local}")
        return False

    ssh_mkdir(osm_year_eddie)

    transferred = 0
    failed = 0
    missing = 0

    for stem in REQUIRED_OSM_STEMS:
        for ext in OSM_EXTENSIONS:
            fname = stem + ext
            local_file = os.path.join(osm_year_local, fname)

            if not os.path.exists(local_file):
                missing += 1
                continue

            remote_dir = f"{EDDIE_USER}@{EDDIE_HOST}:{osm_year_eddie}/"
            ok, err = scp_file(local_file, remote_dir)

            if ok:
                transferred += 1
            else:
                print(f"    ✗ Failed {fname}: {err}")
                failed += 1

    print(f"    Transferred: {transferred} | Failed: {failed} | Not found: {missing}")
    return failed == 0


def transfer_population(country, country_local, country_eddie, year=2024):
    """Transfer the population TIF file."""
    print(f"\n  Population TIF:")

    iso = COUNTRY_ISO.get(country)
    if not iso:
        print(f"    ⚠ No ISO code found for {country}")
        return False

    tif_fname = f"{iso}_pop_{year}_CN_100m_R2025A_v1.tif"
    tif_local = os.path.join(country_local, "population", str(year), tif_fname)
    pop_eddie = f"{country_eddie}/population/{year}"

    if not os.path.exists(tif_local):
        print(f"    ⚠ Population TIF not found: {tif_local}")
        return False

    ssh_mkdir(pop_eddie)
    remote_dir = f"{EDDIE_USER}@{EDDIE_HOST}:{pop_eddie}/"
    ok, err = scp_file(tif_local, remote_dir)

    if ok:
        print(f"    ✓ Done: {tif_fname}")
    else:
        print(f"    ✗ Failed: {err}")
    return ok


def free_local_cache(local_path):
    """Free local OneDrive cache — files remain on OneDrive cloud."""
    try:
        result = subprocess.run(
            f'attrib +U -P /s /d "{local_path}"',
            capture_output=True, text=True, shell=True
        )
        if result.returncode == 0:
            print(f"    ✓ Local cache freed")
        else:
            print(f"    ⚠ Could not free cache — free manually in Explorer (right-click → Free up space)")
    except Exception as e:
        print(f"    ⚠ Could not free cache: {e}")


def transfer_country(country, year=2024):
    """Transfer boundaries, OSM and population data for one country."""
    print(f"\n{'='*60}")
    print(f"  {country.upper()}")
    print(f"  Started: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*60}")

    country_local = os.path.join(ONEDRIVE_BASE, country)
    country_eddie = f"{EDDIE_BASE}/{country.lower()}"

    ssh_mkdir(country_eddie)

    boundaries_ok = transfer_boundaries(country_local, country_eddie)
    osm_ok = transfer_osm(country_local, country_eddie, year)
    pop_ok = transfer_population(country, country_local, country_eddie, year)

    success = boundaries_ok and osm_ok and pop_ok

    if success:
        print(f"\n  Freeing local cache...")
        free_local_cache(os.path.join(country_local, "boundaries"))
        free_local_cache(os.path.join(country_local, "osm", str(year)))
        free_local_cache(os.path.join(country_local, "population", str(year)))
        print(f"\n  ✓ {country} complete")
    else:
        print(f"\n  ✗ {country} had errors — local cache kept")

    return success


def main():
    parser = argparse.ArgumentParser(
        description="Transfer boundaries, OSM and population data to Eddie"
    )
    parser.add_argument(
        "--countries", nargs="+",
        help="Subset of countries (default: all)"
    )
    parser.add_argument(
        "--year", type=int, default=2024,
        help="OSM and population data year (default: 2024)"
    )
    args = parser.parse_args()

    countries = args.countries if args.countries else COUNTRIES

    print("=" * 60)
    print("ONEDRIVE → EDDIE TRANSFER")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Countries: {len(countries)}")
    print(f"Year: {args.year}")
    print(f"Eddie target: {EDDIE_BASE}")
    print("=" * 60)

    successful = []
    failed = []

    for country in countries:
        ok = transfer_country(country, args.year)
        if ok:
            successful.append(country)
        else:
            failed.append(country)

    print(f"\n{'='*60}")
    print("TRANSFER SUMMARY")
    print(f"{'='*60}")
    print(f"Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Successful: {len(successful)}/{len(countries)}")

    if successful:
        print("\n✓ Successful:")
        for c in successful:
            print(f"    {c}")

    if failed:
        print("\n✗ Failed:")
        for c in failed:
            print(f"    {c}")

    print("=" * 60)


if __name__ == "__main__":
    main()