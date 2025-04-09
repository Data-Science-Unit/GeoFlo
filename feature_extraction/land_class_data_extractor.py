# from data_processing.feature_extractors.tile_parsers import TIFTile
from feature_extraction.tile_parsers import TIFTile
import os
import numpy as np
import geopandas as gpd
from tqdm import tqdm
import pandas as pd

INDEX_LAND_CLASSES = {1: "Water", 2: "Trees", 4: "Flooded vegetation", 5: "Crops", 7: "Built Area",
                      8: "Bare ground", 9: "Snow/Ice", 11: "Rangeland"}

CLOUD_CLASS_ID = 10


def calculate_class_ratios_in_area(area_geometry, land_cover_tiles):
    """
    Function that extracts the coverage ratio of each class for a specific area.
    :param area_geometry: Geometry of the specific area, defined as a shapely Polygon
    :param land_cover_tiles: List of TIFTile objects from which to extract the area specific data
    :return: Dictionary, where keys represent the land cover class name and values are the respective coverage ratios
    """

    class_counts = {class_index: 0 for class_index in INDEX_LAND_CLASSES}
    area_land_cover_ratios = {}

    total_class_counts = 0
    total_cloud_coverage_counts = 0

    # Iterate over the TIFTiles
    for land_cover_tile in land_cover_tiles:
        # Extract the land cover information from those tiles that intersect with the area geometry
        if land_cover_tile.intersects_with_polygon(area_geometry):
            extracted_data = land_cover_tile.clip(area_geometry)

            cloud_coverage_in_tile = 0
            for class_id, count in zip(*np.unique(extracted_data, return_counts=True)):

                if class_id == CLOUD_CLASS_ID:
                    cloud_coverage_in_tile = count
                else:
                    class_counts[class_id] += count

            total_class_counts += (len(extracted_data) - cloud_coverage_in_tile)
            total_cloud_coverage_counts += cloud_coverage_in_tile

    # Calculate the class coverage ratios
    for class_id, count in class_counts.items():
        class_cover_ratio = count / total_class_counts
        class_name = INDEX_LAND_CLASSES[class_id]
        area_land_cover_ratios[class_name] = class_cover_ratio

    return area_land_cover_ratios, total_cloud_coverage_counts, total_class_counts


def extract_land_cover_data(path_to_land_cover_tile_directory, area_boundaries, admin_level):
    """
    Function that for each of the areas extracts the coverage ratio for each of the classes (Water, Trees,
    Flooded vegetation, Crops, Built Area, Bare ground, Snow/Ice, Rangeland).
    The land cover tile files and boundaries of areas must be defined in the same coordinate reference system.
    :param path_to_land_cover_tile_directory: Path to the directory containing SENTINEL-2 10M LAND USE/LAND COVER TIF
    image tiles of the respective area
    :param area_boundaries: GeoPandas dataframe containing boundaries of each of the areas
    :param admin_level: Number of the administrative level at which the data extraction is performed
    :return: Dataframe containing the coverage ratios of each class for each of the areas.
    """

    # Load the TIF image tiles
    land_cover_tile_paths = [
        os.path.join(path_to_land_cover_tile_directory, land_cover_tile_file)
        for land_cover_tile_file in os.listdir(path_to_land_cover_tile_directory)
        if land_cover_tile_file != '.gitkeep'
        ]

    land_cover_tiles = []
    for land_cover_tile_path in land_cover_tile_paths:
        land_cover_tiles.append(TIFTile(land_cover_tile_path))

    land_cover_ratios = {land_class: [] for land_class in INDEX_LAND_CLASSES.values()}

    total_pixel_count = 0
    total_cloud_pixel_count = 0

    # Iterate over the areas
    for area_geometry in tqdm(area_boundaries["geometry"]):

        # Extract the class coverage ratios
        class_ratios, area_cloud_pixel_count, area_pixel_count = (
            calculate_class_ratios_in_area(area_geometry, land_cover_tiles))

        # Add the ratios to the dictionary
        for class_name, class_ratio in class_ratios.items():
            land_cover_ratios[class_name].append(class_ratio)

        # Add the total pixel count and total cloud pixel count
        total_pixel_count += area_pixel_count
        total_cloud_pixel_count += area_cloud_pixel_count

    # Create a dataframe to store the class coverage ratios
    area_land_cover_df = pd.DataFrame({f"ADM{admin_level}_PT": area_boundaries[f"ADM{admin_level}_PT"],
                                           f"ADM{admin_level}_PCODE": area_boundaries[f"ADM{admin_level}_PCODE"]})

    for class_name, area_ratios in land_cover_ratios.items():
        area_land_cover_df[class_name] = area_ratios

    cloud_cover_ratio = total_cloud_pixel_count / total_pixel_count
    print(f"{cloud_cover_ratio} of all pixels were covered with 'cloud' class value")

    return area_land_cover_df


if __name__ == "__main__":
    path_to_land_cover_tile_directory = r"C:/Users/Sean O Heir/Documents/research/data/graph_data/land_cover/mozambique/fixed_files"
    admin_shp_path = r"C:/Users/Sean O Heir/Documents/research/GNN-Census-Prediction/downloaded_data/boundaries/moz_admbnda_adm2_ine_20190607.shp"
    area_boundaries = gpd.read_file(admin_shp_path)
    admin_level = 2
    extract_land_cover_data(path_to_land_cover_tile_directory, area_boundaries, admin_level)