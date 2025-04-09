import os
from tqdm import tqdm
import pandas as pd
import geopandas as gpd
import numpy as np
import rasterio
from feature_extraction.tile_parsers import TIFBandTile

# Define band categories for Landsat data
SURFACE_REFLECTANCE_BANDS = [f"SR_B{band_id}" for band_id in range(1, 8)]
SURFACE_TEMPERATURE_BANDS = [
    "ST_B10", "ST_ATRAN", "ST_DRAD", "ST_TRAD", "ST_URAD", "ST_EMIS", "ST_EMSD"
]
INDEX_BANDS = ["NDVI", "NDWI", "NDBI"]

# Combine all bands into a single list
ALL_BANDS = SURFACE_REFLECTANCE_BANDS + SURFACE_TEMPERATURE_BANDS + INDEX_BANDS


def check_tif_validity(file_path):
    try:
        with rasterio.open(file_path) as src:
            print(f"{file_path} is a valid TIFF file.")
            return True
    except rasterio.errors.RasterioIOError:
        print(f"{file_path} is not a valid TIFF file.")
        return False


def extract_landsat_band_data(base_landsat_directory_path, district_boundary_dataframe, admin_level):
    """
    Extracts Landsat band data, calculates mean, standard deviation, 
    and variance for each band within district boundaries.
    
    Args:
        base_landsat_directory_path (str): Path to the base directory of Landsat data.
        district_boundary_dataframe (pd.DataFrame): GeoDataFrame containing district boundaries.
        admin_level (int): Administrative level for aggregation.

    Returns:
        pd.DataFrame: DataFrame with band statistics (mean, std, var) for each district.
    """
    # Directory for the first band
    b1_band_directory = os.path.join(base_landsat_directory_path, "T1_SR_B1")

    # Extract tile identifiers from filenames
    tile_identifiers = [
        "_".join(file_name.split("_")[:-2]) for file_name in os.listdir(b1_band_directory)
    ]
    identifier_band_tiles = {tile_identifier: [] for tile_identifier in tile_identifiers}

    # Load band information for all tiles
    for tile_identifier in tile_identifiers:
        for band_id in ALL_BANDS:
            band_path = os.path.join(
                base_landsat_directory_path, f"T1_{band_id}", f"{tile_identifier}_{band_id}.TIF"
            )
            band_tile = TIFBandTile(band_path, band_id, tile_identifier)
            identifier_band_tiles[tile_identifier].append(band_tile)

    # Collect the first band of each tile
    all_tiles_first_band = [
        identifier_band_tiles[tile_identifier][0] for tile_identifier in identifier_band_tiles
    ]

    band_district_means = {band_id: [] for band_id in ALL_BANDS}
    band_district_stds = {band_id: [] for band_id in ALL_BANDS}
    band_district_vars = {band_id: [] for band_id in ALL_BANDS}

    # Process each district boundary
    for district_boundary in tqdm(district_boundary_dataframe["geometry"]):
        band_values = {band_id: np.array([]) for band_id in ALL_BANDS}

        # Check intersection with tiles and gather data
        for tile_first_band in all_tiles_first_band:
            if tile_first_band.intersects_with_polygon(district_boundary):
                tile_identifier = tile_first_band.tile_identifier

                # Clip data to district boundary
                for tile_band in identifier_band_tiles[tile_identifier]:
                    clipped_values = tile_band.clip(district_boundary)
                    band_id = tile_band.band_name
                    band_values[band_id] = np.concatenate((band_values[band_id], clipped_values))

        # Calculate statistics for each band
        for band_id in ALL_BANDS:
            if len(band_values[band_id]) == 0:
                band_district_mean = 0
                band_district_std = 0
                band_district_var = 0
            else:
                band_district_mean = np.mean(band_values[band_id])
                band_district_std = np.std(band_values[band_id])
                band_district_var = np.var(band_values[band_id])

            band_district_means[band_id].append(band_district_mean)
            band_district_stds[band_id].append(band_district_std)
            band_district_vars[band_id].append(band_district_var)

    # Create DataFrame for aggregated statistics
    aggregate_landsat_df = pd.DataFrame({
        f"ADM{admin_level}_PT": district_boundary_dataframe[f"ADM{admin_level}_PT"],
        f"ADM{admin_level}_PCODE": district_boundary_dataframe[f"ADM{admin_level}_PCODE"]
    })
    for band_id in ALL_BANDS:
        aggregate_landsat_df[f"{band_id}_mean"] = band_district_means[band_id]
        aggregate_landsat_df[f"{band_id}_std"] = band_district_stds[band_id]
        aggregate_landsat_df[f"{band_id}_var"] = band_district_vars[band_id]

    return aggregate_landsat_df


if __name__ == "__main__":
    path_to_landsat_tile_directory = r"C:/Users/Sean O Heir/Documents/research/data/graph_data/landsat_data/2023/utm"
    admin_shp_path = r"C:/Users/Sean O Heir/Documents/research/GNN-Census-Prediction/downloaded_data/boundaries/moz_admbnda_adm2_ine_20190607.shp"
    area_boundaries = gpd.read_file(admin_shp_path)
    area_boundaries = area_boundaries.iloc[0:10]
    admin_level = 2
    res = extract_landsat_band_data(path_to_landsat_tile_directory, area_boundaries, admin_level)
    print(res)

    # # Example usage
    # file_path = r'C:/Users/Sean O Heir/Documents/research/data/graph_data/landsat_data/2023/utm/T1_SR_B1/LC09_L2SP_163075_20240713_20240714_02_T1_SR_B1.TIF'
    # check_tif_validity(file_path)