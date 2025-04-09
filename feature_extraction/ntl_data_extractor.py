import os
import numpy as np
import math
from tqdm import tqdm
import rasterio
from rasterio.mask import mask
import pandas as pd
import geopandas as gpd
from feature_extraction.tile_parsers import TIFTile


def extract_day_night_data_for_district(district_dnb_file_path, district_boundary):
    """
    Calculate mean, standard deviation, and variance of day-night band data.
    
    Parameters:
        district_dnb_file_path (str): The file path to the district's DNB TIF file.
        district_boundary (geometry): The geometry boundary of the district.
        
    Returns:
        tuple: Mean, standard deviation, and variance of the extracted data.
    """
    tif_tile = TIFTile(district_dnb_file_path)
    extracted_dnb_data = tif_tile.clip(district_boundary)
    
    district_dnb_mean = np.mean(extracted_dnb_data)
    district_dnb_std = np.std(extracted_dnb_data)
    district_dnb_var = np.var(extracted_dnb_data)

    return district_dnb_mean, district_dnb_std, district_dnb_var


def get_cloud_cover_percentage(clipped_raster):
    """
    Calculate the percentage of cloud coverage from a clipped raster.

    Parameters:
        clipped_raster (numpy ndarray): The clipped raster data.
        
    Returns:
        int: The count of cloud-covered pixels.
    """
    cloud_band = clipped_raster[0].astype(np.int64)
    shifted_band = cloud_band >> 5
    cloud_count = np.sum((shifted_band & 0b11) == 0b10) + np.sum((shifted_band & 0b11) == 0b11)
    
    return cloud_count


def get_min_cloud_file_per_boundary(boundary_gdf, tiff_file_paths, admin_level):
    """
    Find the TIFF file with the least cloud coverage for each boundary.

    Parameters:
        boundary_gdf (GeoDataFrame): GeoDataFrame containing boundary geometries.
        tiff_file_paths (list): List of file paths to TIFF files.
        
    Returns:
        dict: Mapping of admin codes to the file path with the least cloud coverage.
    """
    least_cloud_data_per_boundary = {row[f'ADM{admin_level}_PCODE']: math.inf for _, row in boundary_gdf.iterrows()}
    file_with_least_cloud = {row[f'ADM{admin_level}_PCODE']: "" for _, row in boundary_gdf.iterrows()}

    for tiff_path in tqdm(tiff_file_paths, desc="Processing TIFF files"):
        with rasterio.open(tiff_path) as raster_file:
            for index, row in boundary_gdf.iterrows():
                admin_code = row[f'ADM{admin_level}_PCODE']
                admin_geom = row['geometry']
                geometry = [admin_geom.__geo_interface__]

                try:
                    clipped_raster, _ = mask(raster_file, geometry, crop=True)
                except ValueError:
                    continue  # Skip geometries that don't intersect with the raster

                cloud_pixel_count = get_cloud_cover_percentage(clipped_raster)

                if cloud_pixel_count < least_cloud_data_per_boundary[admin_code]:
                    least_cloud_data_per_boundary[admin_code] = cloud_pixel_count
                    file_with_least_cloud[admin_code] = tiff_path

    for admin_code in least_cloud_data_per_boundary:
        least_cloud_data_per_boundary[admin_code] = file_with_least_cloud[admin_code]
    
    return least_cloud_data_per_boundary


def extract_stats_for_boundaries(boundary_gdf, admin_file_dict, admin_level):
    """
    Extract statistics for each boundary.

    Parameters:
        boundary_gdf (GeoDataFrame): GeoDataFrame containing boundary geometries.
        admin_file_dict (dict): Mapping of admin codes to file paths.
        
    Returns:
        DataFrame: A DataFrame containing statistics for each boundary.
    """
    results = []
    for admin_code, tif_fpath in tqdm(admin_file_dict.items(), desc="Extracting NTL stats for boundaries"):
        if tif_fpath:
            boundary_row = boundary_gdf.loc[boundary_gdf[f'ADM{admin_level}_PCODE'] == admin_code]
            admin_geom = boundary_row['geometry'].values[0]
            pt = boundary_row[f'ADM{admin_level}_PT'].values[0]
            
            try:
                mean, std, var = extract_day_night_data_for_district(tif_fpath, admin_geom)
                results.append({
                    f"ADM{admin_level}_PCODE": admin_code,
                    f"ADM{admin_level}_PT": pt,
                    "NTL_mean": mean,
                    "NTL_std": std,
                    "NTL_variance": var
                })
            except Exception as e:
                print(f"Error processing {admin_code}: {e}")

    return pd.DataFrame(results)


def extract_ntl_data_for_boundaries(boundary_gdf, path_to_tiff_files, admin_level):
    """
    Process TIFF files to extract statistics for boundaries.

    Parameters:
        boundary_path (str): File path to the boundary GeoJSON/Shapefile.
        path_to_tiff_files (str): Directory path containing TIFF files.
        
    Returns:
        DataFrame: A DataFrame with statistics for each boundary.
    """
    tif_files = os.listdir(path_to_tiff_files)
    full_paths = [os.path.join(path_to_tiff_files, file) for file in tif_files]

    print("Finding best file for each administrative boundary...")
    best_file_per_boundary_dict = get_min_cloud_file_per_boundary(boundary_gdf, full_paths, admin_level)

    print("Extracting stats for each boundary with best file...")
    return extract_stats_for_boundaries(boundary_gdf, best_file_per_boundary_dict, admin_level)


if __name__ == "__main__":
    # Define paths and parameters
    boundary_file_path = r"C:/Users/Sean O Heir/Documents/research/GNN-Census-Prediction/downloaded_data/boundaries/moz_admbnda_adm2_ine_20190607.shp"
    tiff_directory = r"C:/Users/Sean O Heir/Documents/research/data/graph_data/ntl/2023/masked"
    admin_level = 2  # Define the admin level you are working with
    
    # Load GeoDataFrame
    boundary_gdf = gpd.read_file(boundary_file_path)
    
    # Process TIFF files and extract statistics
    stats_df = extract_ntl_data_for_boundaries(boundary_gdf, tiff_directory, admin_level)
    
    # Output results
    print(stats_df)