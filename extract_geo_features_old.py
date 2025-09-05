import os
import yaml
import argparse
import pandas as pd
import geopandas as gpd
from functools import reduce

from feature_extraction.area_extractor import extract_admin_boundary_area_km2
from feature_extraction.land_class_data_extractor import extract_land_cover_data
from feature_extraction.landsat_data_extractor import extract_landsat_band_data
from feature_extraction.osm_data_extractor import extract_all_osm_features
from feature_extraction.vida_buildings_data_extractor import extract_building_data_for_boundaries
from feature_extraction.ntl_data_extractor_v2 import extract_ntl_data_for_boundaries


def read_config_file(fpath):
    """
    Load the configuration settings from the specified YAML file.

    Args:
        fpath (str): Path to the config YAML file.

    Returns:
        dict: Configuration settings.
    """
    with open(fpath, 'r') as file:
        config = yaml.safe_load(file)
    return config

def merge_dataframes(dataframes, admin_level):
    """
    Merge a list of DataFrames on specified admin level columns.

    Args:
        dataframes (list): List of DataFrames to merge.
        admin_level (int): Admin level for column specification.

    Returns:
        DataFrame: Merged DataFrame.
    """
    merge_key = f"ADM{admin_level}_PCODE"
    name_col = f"ADM{admin_level}_PT"

    # Ensure only the first dataframe retains the ADM*_PT column
    for i in range(1, len(dataframes)):
        if name_col in dataframes[i].columns:
            dataframes[i] = dataframes[i].drop(columns=[name_col])

    return reduce(lambda left, right: pd.merge(
        left, right,
        on=[merge_key],
        how='outer'), dataframes)

def prepare_boundaries_gdf(path, admin_level, original_admin_code_column, original_admin_name_column):
    """
    Prepare administrative boundaries GeoDataFrame with standardized column names.

    Parameters:
    path (str): Path to the file containing the geospatial data.
    admin_level (int): The administrative level to customize the column names.
    original_admin_code_column (str): The original column name for administrative code.
    original_admin_name_column (str): The original column name for administrative name.

    Returns:
    GeoDataFrame: A GeoDataFrame with renamed administrative code and name columns.
    """
    
    # Load the geospatial data into a GeoDataFrame
    admin_boundaries_gdf = gpd.read_file(path)

    # template for code and name column post-fix to be replaced by admin_level
    admin_X_mappings = {
        "code_column": "ADMX_PCODE", # Template code column
        "name_column": "ADMX_PT"    # Template name column
    }
    
    # Create new column names for the given administrative level
    new_admin_code_column = admin_X_mappings["code_column"].replace("X", str(admin_level))
    new_admin_name_column = admin_X_mappings["name_column"].replace("X", str(admin_level))

    # Rename the original columns to the new standardised column names
    admin_boundaries_gdf = admin_boundaries_gdf.rename(columns={
        original_admin_code_column: new_admin_code_column,
        original_admin_name_column: new_admin_name_column
    })
    
    return admin_boundaries_gdf


def extract_features_for_administrative_unit(config):
    """
    Extracts various features for each administrative unit based on provided configurations.

    Args:
        config (dict): Configuration settings from YAML file.
    """
    # TODO add in logic to read in extracted csv file if available 
    # TODO save extracted features every time it comepletes a step

    # Load config variables
    admin_level = config['admin_information']['admin_level']
    boundary_file_path = config['admin_information']['boundary_path']
    admin_code_column = config['admin_information']['admin_code_column']
    admin_name_column = config['admin_information']['admin_name_column']

    data_base_dir = config['data_information']['base_dir']
    data_year = config['data_information']['year']

    # Output path and file name
    output_dir = config['data_information']['output_extracted_features_dir']
    os.makedirs(output_dir, exist_ok=True)
    output_fname = f"admin_{admin_level}_extracted_features.csv"
    output_fpath = os.path.join(output_dir, output_fname)

    # Read in admin shapefile as GeoDataFrame
    admin_boundaries_gdf = prepare_boundaries_gdf(
        boundary_file_path, admin_level, admin_code_column, admin_name_column)

    print(f"Extracting features for each admin level {admin_level} unit...")

    # Obtain area (km²) of each admin
    print(f"Calculating area (km2) for each admin level {admin_level} unit")
    admin_areas = extract_admin_boundary_area_km2(admin_boundaries_gdf, admin_level)

    # Obtain land cover classification data for each of the districts
    print("Extracting ESRI land cover data for administrative units")
    esri_land_cover_path = config.get('existing_extracted_features', {}).get('esri_land_cover', '')
    if esri_land_cover_path and os.path.exists(esri_land_cover_path):
        print(f"Extracted land cover file found at {esri_land_cover_path}")
        print(f"Reading csv file into memory")
        extracted_land_cover_data = pd.read_csv(esri_land_cover_path)
    else:
        esri_land_cover_dir = os.path.join(data_base_dir, f'esri_land_class/{data_year}/preprocessed')
        extracted_land_cover_data = extract_land_cover_data(
            esri_land_cover_dir, admin_boundaries_gdf, admin_level)
        extracted_land_cover_data.to_csv(r"C:\Users\Sean O Heir\Documents\research\data\ethiopia\extracted_features_test\2023\adm3_esri_land_cover.csv", index=False)
        
    # Obtain Landsat band data for each of the districts
    print("Extracting surface temperature and reflectance band data from Landsat")
    landsat_path = config.get('existing_extracted_features', {}).get('landsat', '')
    if landsat_path and os.path.exists(landsat_path):
        print(f"Extracted landsat features file found at {landsat_path}")
        print(f"Reading csv file into memory")
        extracted_landsat_band_data = pd.read_csv(landsat_path)
    else:
        landsat_dir = os.path.join(data_base_dir, f'landsat/{data_year}/masked')
        extracted_landsat_band_data = extract_landsat_band_data(
            landsat_dir, admin_boundaries_gdf, admin_level)
    
    # Obtain OSM features for each of the districts
    print("Extracting features from OSM maps")
    extracted_osm_path = config.get('existing_extracted_features', {}).get('osm', '')
    if extracted_osm_path and os.path.exists(extracted_osm_path):
        print(f"Extracted OSM file found at {extracted_osm_path}")
        print(f"Reading csv file into memory")
        extracted_osm_data = pd.read_csv(extracted_osm_path)
    else:
        osm_shapefile_directory_path = os.path.join(data_base_dir, f'osm/{data_year}')
        extracted_osm_data = extract_all_osm_features(
            osm_shapefile_directory_path, admin_boundaries_gdf, admin_level)
        extracted_osm_data.to_csv(r"C:\Users\Sean O Heir\Documents\research\data\ethiopia\extracted_features_test\2023\adm3_osm.csv", index=False)

    # Extract building counts and area from building footprints for each of the districts
    print("Extracting buildings data from VIDA dataset")
    # TODO: revisit - still want to keep this check?
    buildings_path = config.get('existing_extracted_features', {}).get('buildings', '')

    if buildings_path and os.path.exists(buildings_path):
        print(f"Extracted building features file found at {buildings_path}")
        print(f"Reading csv file into memory")
        extracted_buildings_data = pd.read_csv(buildings_path)
    else:
        buildings_dir = os.path.join(data_base_dir, 'buildings')
        extracted_buildings_data = extract_building_data_for_boundaries(admin_boundaries_gdf, buildings_dir, admin_level)
        extracted_buildings_data.to_csv(r"C:\Users\Sean O Heir\Documents\research\data\ethiopia\extracted_features_test\2023\adm3_buildings.csv", index=False)

    # Obtain day and night band data for each of the districts
    print("Extracting Day/Night Band values from VNP46A1 for each of the districts")
    extracted_ntl_path = config.get('existing_extracted_features', {}).get('ntl', '')
    if extracted_ntl_path and os.path.exists(extracted_ntl_path):
        print(f"Extracted OSM file found at {extracted_ntl_path}")
        print(f"Reading csv file into memory")
        extracted_ntl_data = pd.read_csv(extracted_ntl_path)
    else:
        ntl_dir = os.path.join(data_base_dir, f'ntl/{data_year}/preprocessed')
        extracted_ntl_data = extract_ntl_data_for_boundaries(ntl_dir, admin_boundaries_gdf, admin_level)
        extracted_ntl_data.to_csv(r"C:\Users\Sean O Heir\Documents\research\data\ethiopia\extracted_features_test\2023\adm3_ntl.csv", index=False)

    feature_dataframes = [
        admin_areas, extracted_land_cover_data, extracted_landsat_band_data,
        extracted_osm_data, extracted_buildings_data, extracted_ntl_data
    ]

    # Merge all DataFrames
    merged_data = merge_dataframes(feature_dataframes, admin_level)

    # merged_data['building_density_km2'] = merged_data['building_area_km2'] / merged_data['admin_boundary_area']
    # merged_data = merged_data.drop(columns=['building_area_km2'])
    
    merged_data.to_csv(output_fpath, index=False)
    

if __name__ == "__main__":
    # Set up argument parser for managing command-line inputs
    parser = argparse.ArgumentParser(description="Process configuration file")
    parser.add_argument('config_file', type=str,
                        help='Path to the configuration YAML file')
    
    # Parse the command-line arguments
    args = parser.parse_args()

    with open(args.config_file, 'r') as file:
        config = yaml.safe_load(file)
    
    extract_features_for_administrative_unit(config)
