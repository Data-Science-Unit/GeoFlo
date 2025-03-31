import geopandas as gpd
import pandas as pd
import math
from tqdm import tqdm
import os


def calculate_utm_zone_epsg_code(district_geometry):
    center_longitude = district_geometry.centroid.x
    utm_zone_number = math.floor((center_longitude + 180) / 6) + 1
    epsg_code = 32600 + utm_zone_number if district_geometry.centroid.y >= 0 else 32700 + utm_zone_number

    return epsg_code


def extract_road_length(osm_road_shapefile_path, district_boundary_dataframe):
    osm_roads_dataframe = gpd.read_file(osm_road_shapefile_path).set_crs("EPSG:4326")

    road_lengths = []
    for district_boundary in district_boundary_dataframe["geometry"]:
        utm_epsg_code = calculate_utm_zone_epsg_code(district_boundary)

        roads_in_district = gpd.clip(osm_roads_dataframe, district_boundary)
        roads_in_district = roads_in_district.to_crs(f"EPSG:{utm_epsg_code}")

        road_length = sum(roads_in_district.length) / 1000
        road_lengths.append(road_length)

    return road_lengths


def extract_point_count(osm_point_shapefile_path, district_boundary_dataframe):
    osm_points_dataframe = gpd.read_file(osm_point_shapefile_path)

    points_in_districts = []
    for district_boundary in district_boundary_dataframe["geometry"]:
        points_in_district = len(osm_points_dataframe[osm_points_dataframe.within(district_boundary)])
        points_in_districts.append(points_in_district)

    return points_in_districts


def extract_all_osm_features(osm_directory_path, district_boundary_dataframe, admin_level):
    osm_point_feature_shapefiles = {"traffic": ["gis_osm_traffic_a_free_1.shp", "gis_osm_traffic_free_1.shp"],
                                    "transport": ["gis_osm_transport_a_free_1.shp", "gis_osm_transport_free_1.shp"],
                                    "places": ["gis_osm_places_a_free_1.shp", "gis_osm_places_free_1.shp"],
                                    "pofw": ["gis_osm_pofw_a_free_1.shp", "gis_osm_pofw_free_1.shp"],
                                    "pois": ["gis_osm_pois_a_free_1.shp", "gis_osm_pois_free_1.shp"]}

    osm_road_feature_shapefiles = ["gis_osm_railways_free_1.shp", "gis_osm_roads_free_1.shp"]

    osm_features_districts = {}

    print("Extracting OSM count features")
    for osm_point_feature in tqdm(osm_point_feature_shapefiles):
        feature_name = f"osm_{osm_point_feature}"

        point_count = [0 for district in range(len(district_boundary_dataframe))]

        for feature_shape_file in osm_point_feature_shapefiles[osm_point_feature]:
            full_shapefile_path = os.path.join(osm_directory_path, feature_shape_file)
            point_count_in_shapefile = extract_point_count(full_shapefile_path, district_boundary_dataframe)
            point_count = [point_count_1 + point_count_2 for point_count_1, point_count_2 in
                           zip(point_count, point_count_in_shapefile)]
        osm_features_districts[feature_name] = point_count

    print("Extracting OSM length features")
    for osm_road_feature_shapefile in tqdm(osm_road_feature_shapefiles):
        feature_name = "_".join(osm_road_feature_shapefile.split("_")[1:3])

        full_shapefile_path = os.path.join(osm_directory_path, osm_road_feature_shapefile)
        road_length = extract_road_length(full_shapefile_path, district_boundary_dataframe)
        osm_features_districts[feature_name] = road_length

    osm_features_dataframe = pd.DataFrame({f"ADM{admin_level}_PT": district_boundary_dataframe[f"ADM{admin_level}_PT"],
                                           f"ADM{admin_level}_PCODE": district_boundary_dataframe[f"ADM{admin_level}_PCODE"]})
    osm_features_dataframe = osm_features_dataframe.assign(**osm_features_districts)

    return osm_features_dataframe



