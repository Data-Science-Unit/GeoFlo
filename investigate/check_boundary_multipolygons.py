"""
Diagnostic script to check all country shapefiles for MultiPolygon geometries
and duplicate PCODE rows — the two issues handled by boundary_fix.py.

For each country, automatically detects the bottom two admin levels from
whatever shapefiles are present, and picks the best shapefile per level
using the priority: corrected+em > corrected > em > plain.

Run from your local machine:
    python check_boundary_multipolygons.py

Results are printed to console and saved to:
    boundary_diagnosis.csv      — one row per shapefile checked
    boundary_best_templates.csv — one row per country with recommended
                                  template path and admin levels for GeoFlo
"""

import os
import glob
import re
import pandas as pd
import geopandas as gpd
from shapely.geometry import MultiPolygon


BASE = "C:/Users/Sean O Heir/OneDrive - University of Edinburgh/Documents/research/data"

# All countries to check — just folder names, everything else is auto-detected
COUNTRIES = [
    "angola",
    "botswana",
    "burkinaFaso",
    "cameroon",
    "cote-divoire",
    "democraticRepublicOfCongo",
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
    "sierraLeone",
    "south-africa",
    "south-sudan",
    "tanzania",
    "togo",
    "uganda",
    "zambia",
    "zimbabwe",
]

# Skip words that indicate non-boundary shapefiles
SKIP_KEYWORDS = ['lines', 'points', 'capitals', 'ALL', 'zip', 'roads', 'rivers']


def shapefile_priority(fname):
    """
    Score a shapefile by naming convention preference.
    Lower score = higher priority.
    Priority: corrected+em (0) > corrected (1) > em (2) > plain (3)
    """
    fname = fname.lower()
    has_corrected = 'corrected' in fname
    has_em = '_em' in fname
    if has_corrected and has_em:
        return 0
    elif has_corrected:
        return 1
    elif has_em:
        return 2
    else:
        return 3


def extract_admin_level(fname):
    """
    Extract admin level integer from a shapefile name.
    Handles patterns like adm1, adm2, admin1, admin2.
    Returns None if no level found.
    """
    match = re.search(r'adm(?:in)?(\d+)', fname, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def get_boundaries_folder(country):
    return os.path.join(BASE, country, "boundaries")


def get_all_shapefiles(folder):
    """
    Get all relevant shapefiles in a boundaries folder,
    excluding fixed versions and non-boundary files.
    """
    all_shps = glob.glob(os.path.join(folder, "*.shp"))
    result = []
    for shp in all_shps:
        fname = os.path.basename(shp)
        if '_fixed' in fname:
            continue
        if any(kw.lower() in fname.lower() for kw in SKIP_KEYWORDS):
            continue
        if 'adm' not in fname.lower():
            continue
        result.append(shp)
    return result


def get_best_shapefiles_by_level(folder):
    """
    For each admin level found in the boundaries folder, pick the best
    shapefile according to the priority: corrected+em > corrected > em > plain.

    Returns:
        dict: {admin_level: best_shp_path}
    """
    all_shps = get_all_shapefiles(folder)

    by_level = {}
    for shp in all_shps:
        fname = os.path.basename(shp)
        level = extract_admin_level(fname)
        if level is None:
            continue
        if level not in by_level:
            by_level[level] = []
        by_level[level].append(shp)

    best = {}
    for level, shps in by_level.items():
        shps_sorted = sorted(shps, key=lambda s: shapefile_priority(os.path.basename(s)))
        best[level] = shps_sorted[0]

    return best


def get_bottom_two_levels(best_by_level):
    """
    From a dict of {level: path}, return the two highest level numbers
    (i.e. the most granular admin levels).
    """
    levels = sorted(best_by_level.keys())
    if len(levels) < 2:
        return levels
    return levels[-2:]


def get_pcode_col(gdf):
    """Find the PCODE column in a GeoDataFrame."""
    candidates = [c for c in gdf.columns if 'PCODE' in c.upper()]
    if not candidates:
        return None
    return sorted(candidates)[-1]


def check_shapefile(shp_path):
    """
    Check a single shapefile for MultiPolygon geometries and duplicate PCODEs.
    Returns a dict of results.
    """
    try:
        gdf = gpd.read_file(shp_path)
    except Exception as e:
        return {'error': str(e)}

    pcode_col = get_pcode_col(gdf)
    total_rows = len(gdf)

    multi_mask = gdf.geometry.apply(
        lambda x: isinstance(x, MultiPolygon) and len(x.geoms) > 1
    )
    multi_count = multi_mask.sum()
    multi_pcodes = gdf[multi_mask][pcode_col].tolist() if pcode_col else []

    if pcode_col:
        counts = gdf[pcode_col].value_counts()
        dup_pcodes = counts[counts > 1].index.tolist()
        dup_count = len(dup_pcodes)
    else:
        dup_pcodes = []
        dup_count = 0

    return {
        'total_rows': total_rows,
        'pcode_col': pcode_col,
        'multipolygon_count': multi_count,
        'multipolygon_pcodes': multi_pcodes[:10],
        'duplicate_pcode_count': dup_count,
        'duplicate_pcodes': dup_pcodes[:10],
        'needs_fix': multi_count > 0 or dup_count > 0,
        'error': None
    }


def derive_template_path(parent_shp_path, parent_level):
    """
    Given the best parent-level shapefile path, derive the adm1 template
    by replacing the level number with '1' so GeoFlo can substitute levels.
    """
    fname = os.path.basename(parent_shp_path)
    template_fname = re.sub(
        r'(adm(?:in)?)' + str(parent_level),
        r'\g<1>1',
        fname,
        flags=re.IGNORECASE
    )
    return os.path.join(os.path.dirname(parent_shp_path), template_fname)


def main():
    print("=" * 80)
    print("BOUNDARY DIAGNOSTIC — AUTO LEVEL DETECTION")
    print("=" * 80)

    results = []
    template_results = []

    for country in COUNTRIES:
        print(f"\n{country.upper()}")
        print("-" * len(country))

        folder = get_boundaries_folder(country)

        if not os.path.isdir(folder):
            print(f"  ✗ Boundaries folder not found: {folder}")
            results.append({
                'country': country,
                'shapefile': 'NOT FOUND',
                'admin_level': None,
                'total_rows': None,
                'multipolygon_count': None,
                'duplicate_pcode_count': None,
                'needs_fix': None,
                'error': 'Boundaries folder not found'
            })
            continue

        best_by_level = get_best_shapefiles_by_level(folder)

        if not best_by_level:
            print(f"  ⚠ No admin shapefiles found in {folder}")
            continue

        bottom_two = get_bottom_two_levels(best_by_level)
        print(f"  Detected levels: {sorted(best_by_level.keys())} → using bottom two: {bottom_two}")

        for level in bottom_two:
            shp_path = best_by_level[level]
            fname = os.path.basename(shp_path)
            result = check_shapefile(shp_path)

            if result.get('error'):
                print(f"  ✗ Error reading {fname}: {result['error']}")
            else:
                status = "⚠ NEEDS FIX" if result['needs_fix'] else "✓ OK"
                print(f"  {status} | ADM{level} | {fname}")
                print(f"    Rows: {result['total_rows']} | "
                      f"MultiPolygons: {result['multipolygon_count']} | "
                      f"Duplicate PCODEs: {result['duplicate_pcode_count']}")
                if result['multipolygon_pcodes']:
                    print(f"    MultiPolygon PCODEs (first 10): {result['multipolygon_pcodes']}")
                if result['duplicate_pcodes']:
                    print(f"    Duplicate PCODEs (first 10): {result['duplicate_pcodes']}")

            results.append({
                'country': country,
                'shapefile': fname,
                'admin_level': level,
                'total_rows': result.get('total_rows'),
                'multipolygon_count': result.get('multipolygon_count'),
                'duplicate_pcode_count': result.get('duplicate_pcode_count'),
                'needs_fix': result.get('needs_fix'),
                'error': result.get('error')
            })

        # Derive template path from parent level shapefile
        parent_level = bottom_two[0]
        parent_shp = best_by_level[parent_level]
        template_path = derive_template_path(parent_shp, parent_level)

        template_results.append({
            'country': country,
            'parent_level': bottom_two[0],
            'child_level': bottom_two[1],
            'admin_levels': f"{bottom_two[0]}:{bottom_two[1]}",
            'parent_shp': os.path.basename(best_by_level[bottom_two[0]]),
            'child_shp': os.path.basename(best_by_level[bottom_two[1]]),
            'template_path': template_path,
        })

    # Save results
    df = pd.DataFrame(results)
    df.to_csv("boundary_diagnosis.csv", index=False)

    template_df = pd.DataFrame(template_results)
    template_df.to_csv("boundary_best_templates.csv", index=False)

    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)

    needs_fix = df[df['needs_fix'] == True]
    print(f"\nShapefiles needing fixes: {len(needs_fix)} / {len(df[df['error'].isna()])}")

    if len(needs_fix) > 0:
        print("\nCountries/levels with issues:")
        for _, row in needs_fix.iterrows():
            print(f"  {row['country']:25s} | ADM{row['admin_level']} | "
                  f"{row['shapefile']:50s} | "
                  f"MultiPolygons: {row['multipolygon_count']} | "
                  f"Duplicate PCODEs: {row['duplicate_pcode_count']}")

    print("\n" + "=" * 80)
    print("RECOMMENDED TEMPLATES FOR GEOFLO")
    print("=" * 80)
    print(template_df[['country', 'admin_levels', 'template_path']].to_string(index=False))

    print(f"\nFull results saved to: boundary_diagnosis.csv")
    print(f"Template recommendations saved to: boundary_best_templates.csv")
    print("=" * 80)


if __name__ == "__main__":
    main()