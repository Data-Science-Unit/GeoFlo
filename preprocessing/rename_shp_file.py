"""
Uppercase all non-geometry column names in a geospatial file
and save the modified file to disk.

Usage:
    python uppercase_columns.py input.shp output.shp
"""

import sys
import geopandas as gpd


def uppercase_columns_except_geometry(input_path, output_path):
    """
    Load a shapefile/GeoPackage/geo file, convert all non-geometry
    column names to uppercase, and save to disk.
    """
    # Load file
    gdf = gpd.read_file(input_path)

    # Identify geometry column name
    geom_col = gdf.geometry.name

    # Uppercase all non-geometry column names
    gdf.columns = [
        col.upper() if col != geom_col else col
        for col in gdf.columns
    ]

    # Save to disk
    gdf.to_file(output_path)

    print(f"Saved with uppercase columns: {output_path}")


def main():
    if len(sys.argv) != 3:
        print("Usage: python uppercase_columns.py input_file output_file")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2]

    uppercase_columns_except_geometry(input_path, output_path)


if __name__ == "__main__":
    main()
