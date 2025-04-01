import os
import yaml
import pandas as pd
import geopandas as gpd
from functools import reduce

from feature_extraction.area_extractor import extract_admin_boundary_area_km2
from feature_extraction.land_class_data_extractor import extract_land_cover_data
from feature_extraction.landsat_data_extractor import extract_landsat_band_data
from feature_extraction.osm_data_extractor import extract_all_osm_features
from feature_extraction.vida_buildings_data_extractor import extract_building_data_for_boundaries
from feature_extraction.ntl_data_extractor import extract_ntl_data_for_boundaries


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
    return reduce(lambda left, right: pd.merge(
        left, right,
        on=[f"ADM{admin_level}_PT", f"ADM{admin_level}_PCODE"],
        how='outer'), dataframes)

def extract_features_for_administrative_unit(config):
    """
    Extracts various features for each administrative unit based on provided configurations.

    Args:
        config (dict): Configuration settings from YAML file.
    """
    # TODO add in logic to read in extracted csv file if available 

    # Load config variables
    admin_level = config['admin_information']['admin_level']
    boundary_file_path = config['admin_information']['boundary_path']
    data_base_dir = config['data_information']['base_dir']
    data_year = config['data_information']['year']

    # Output path and file name
    output_dir = config['data_information']['output_extracted_features_dir']
    os.makedirs(output_dir, exist_ok=True)
    output_fname = f"admin_{admin_level}_extracted_features.csv"
    output_fpath = os.path.join(output_dir, output_fname)

    # Read in admin shapefile as GeoDataFrame
    admin_boundaries_gdf = gpd.read_file(boundary_file_path)

    print(f"Extracting features for each admin level {admin_level} unit...")

    # Obtain area (km²) of each admin
    print(f"Calculating area (km2) for each admin level {admin_level} unit")
    admin_areas = extract_admin_boundary_area_km2(admin_boundaries_gdf, admin_level)

    # Obtain land cover classification data for each of the districts
    print("Extracting ESRI land cover data for administrative units")
    esri_land_cover_dir = os.path.join(data_base_dir, f'land_cover/{data_year}/raw')
    extracted_land_cover_data = extract_land_cover_data(
        esri_land_cover_dir, admin_boundaries_gdf, admin_level)
    
    # Obtain Landsat band data for each of the districts
    print("Extracting surface temperature and reflectance band data from Landsat")
    landsat_dir = os.path.join(data_base_dir, f'landsat/{data_year}/masked')
    extracted_landsat_band_data = extract_landsat_band_data(
        landsat_dir, admin_boundaries_gdf, admin_level)
    
    # Obtain OSM features for each of the districts
    print("Extracting features from OSM maps")
    osm_shapefile_directory_path = os.path.join(data_base_dir, f'osm/{data_year}')
    extracted_osm_data = extract_all_osm_features(
        osm_shapefile_directory_path, admin_boundaries_gdf, admin_level)

    # Extract building counts and area from building footprints for each of the districts
    print("Extracting buildings data from VIDA dataset")
    buildings_path = config.get('existing_extracted_features', {}).get('buildings', '')

    if buildings_path and os.path.exists(buildings_path):
        print(f"Extracted building features file found at {buildings_path}")
        print(f"Reading csv file into memory")
        extracted_buildings_data = pd.read_csv(buildings_path)
    else:
        buildings_dir = os.path.join(data_base_dir, f'buildings/{data_year}')
        extracted_buildings_data = extract_building_data_for_boundaries(admin_boundaries_gdf, buildings_dir, admin_level)

    # Obtain day and night band data for each of the districts
    print("Extracting Day/Night Band values from VNP46A1 for each of the districts")
    ntl_dir = os.path.join(data_base_dir, f'ntl/{data_year}/masked')
    extracted_ntl_data = extract_ntl_data_for_boundaries(admin_boundaries_gdf, ntl_dir, admin_level)

    feature_dataframes = [
        admin_areas, extracted_land_cover_data, extracted_landsat_band_data,
        extracted_osm_data, extracted_buildings_data, extracted_ntl_data
    ]

    # Merge all DataFrames
    merged_data = merge_dataframes(feature_dataframes, admin_level)
    merged_data.to_csv(output_fpath, index=False)
    

if __name__ == "__main__":
    # Example usage
    config_path = r"C:\Users\Sean O Heir\Documents\research\GNN-Census-Prediction\data_processing\config\feature_extraction_config.yml"
    config = read_config_file(config_path)
    extract_features_for_administrative_unit(config)
