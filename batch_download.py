"""
Batch GeoFlo download script — runs 1_data_download.py for all countries.
Place this script in your GeoFlo root directory alongside 1_data_download.py.
Place all country YAML configs in a 'configs' subfolder.

Run from your GeoFlo environment:
    python batch_download.py

Or to run a subset of countries:
    python batch_download.py --countries angola botswana kenya
"""

import subprocess
import sys
import os
from datetime import datetime

# Path to configs folder — adjust if you put them elsewhere
CONFIGS_DIR = os.path.join(os.path.dirname(__file__), "configs")

# All countries in order — reorder or comment out as needed
COUNTRIES = [
    "angola",
    "botswana",
    "burkinafaso",
    "cameroon",
    "cote-divoire",
    "democraticrepublicofcongo",
    "ethiopia",
    "gambia",
    "ghana",
    "kenya",
    "liberia",
    "madagascar",
    "malawi",
    "mali",
    "mauritania",
    "mozambique",
    "namibia",
    "niger",
    "rwanda",
    "senegal",
    "sierraleone",
    "south-africa",
    "south-sudan",
    "tanzania",
    "togo",
    "uganda",
    "zambia",
    "zimbabwe",
]


def run_country(country, script_path, configs_dir):
    config_path = os.path.join(configs_dir, f"{country}.yaml")

    if not os.path.exists(config_path):
        print(f"  ✗ Config not found: {config_path}")
        return False

    print(f"\n{'=' * 60}")
    print(f"  {country.upper()}")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 60}")

    result = subprocess.run(
        [sys.executable, script_path, config_path],
        capture_output=False,  # stream output directly to console
    )

    if result.returncode == 0:
        print(f"  ✓ {country} completed successfully")
        return True
    else:
        print(f"  ✗ {country} failed with exit code {result.returncode}")
        return False


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Batch GeoFlo download for all countries")
    parser.add_argument(
        "--countries",
        nargs="+",
        help="Optional subset of countries to run (e.g. --countries angola kenya)"
    )
    parser.add_argument(
        "--configs-dir",
        type=str,
        default=CONFIGS_DIR,
        help=f"Path to configs directory (default: {CONFIGS_DIR})"
    )
    args = parser.parse_args()

    script_path = os.path.join(os.path.dirname(__file__), "1_data_download.py")
    configs_dir = args.configs_dir
    countries = args.countries if args.countries else COUNTRIES

    print("=" * 60)
    print("GEOFLO BATCH DOWNLOAD")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Countries: {len(countries)}")
    print(f"Configs dir: {configs_dir}")
    print("=" * 60)

    successful = []
    failed = []

    for country in countries:
        success = run_country(country, script_path, configs_dir)
        if success:
            successful.append(country)
        else:
            failed.append(country)

    print(f"\n{'=' * 60}")
    print("BATCH DOWNLOAD SUMMARY")
    print(f"{'=' * 60}")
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