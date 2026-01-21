#!/usr/bin/env python3
import os
import sys
import yaml
import geopandas as gpd
from rasterstats import zonal_stats

def extract_population_counts_from_tif_generic(
    population_count_tif_file_path,
    boundary_shapefile_path,
    output_file_path,
    code_column="ADM3_PCODE",
    round_results=False,
    all_touched=True
):
    """
    Generalized population extraction using rasterstats.zonal_stats.
    """

    print("🔹 Creating output directory (if missing)...")
    os.makedirs(os.path.dirname(output_file_path), exist_ok=True)

    print(f"🔹 Reading shapefile: {boundary_shapefile_path}")
    boundaries_df = gpd.read_file(boundary_shapefile_path)

    if code_column not in boundaries_df.columns:
        raise ValueError(f"❌ Column '{code_column}' not found in shapefile. Available columns: {list(boundaries_df.columns)}")

    print(f"   ➡️ Loaded {len(boundaries_df)} polygons with identifier '{code_column}'")

    print(f"🔹 Running zonal statistics on raster: {population_count_tif_file_path}")
    stats = zonal_stats(
        boundaries_df,
        population_count_tif_file_path,
        stats="sum",
        all_touched=all_touched,
        geojson_out=False
    )
    print("   ✅ Zonal statistics complete")

    print("🔹 Attaching results to dataframe...")
    boundaries_df["T_TL"] = [s["sum"] if s["sum"] is not None else 0 for s in stats]

    if round_results:
        print("   ➡️ Rounding population counts to nearest integer")
        boundaries_df["T_TL"] = boundaries_df["T_TL"].round().astype(int)

    # Create output dataframe with only code and population
    output_df = boundaries_df[[code_column, "T_TL"]]

    print(f"🔹 Saving results to CSV: {output_file_path}")
    output_df.to_csv(output_file_path, index=False)
    print("   ✅ File saved successfully")
    print("🎉 Done!")


def main(config_path):
    print(f"📂 Loading configuration from: {config_path}")
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)

    extract_population_counts_from_tif_generic(
        population_count_tif_file_path=config["population_count_tif"],
        boundary_shapefile_path=config["boundary_shapefile"],
        output_file_path=config["output_csv"],
        code_column=config.get("code_column", "ADM3_PCODE"),
        round_results=config.get("round_results", False),
        all_touched=config.get("all_touched", True),
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("❌ Usage: python extract_population.py config.yml")
        sys.exit(1)

    config_file = sys.argv[1]
    main(config_file)
