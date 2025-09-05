import argparse
import yaml
from datetime import datetime, timedelta
import calendar
import ee
import ee.batch
import geopandas as gpd
from shapely.geometry import mapping


def create_date_range(year, month):
    """
    Create a date range for a given month.

    Args:
        year (int): Year of interest.
        month (int): Month of interest.

    Returns:
        tuple: Start and end dates for the given month, with end date inclusive.
    """
    start_date = datetime(year, month, 1)
    _, last_day = calendar.monthrange(year, month)
    end_date = datetime(year, month, last_day) + timedelta(days=1)
    return start_date, end_date


def generate_date_list(year, month):
    """
    Generate a list of dates for a given month.

    Args:
        year (int): Year of interest.
        month (int): Month of interest.

    Returns:
        list: List of date objects for each day in the month.
    """
    start_date = datetime(year, month, 1)
    _, last_day = calendar.monthrange(year, month)
    end_date = datetime(year, month, last_day) + timedelta(days=1)

    date_list = []
    current_date = start_date
    while current_date < end_date:
        date_list.append(current_date)
        current_date += timedelta(days=1)
    
    return date_list


def read_shp_file(boundary_pth):
    """
    Reads a shapefile and returns a GeoDataFrame.

    Args:
        boundary_pth (str): Path to the shapefile.

    Returns:
        GeoDataFrame: A GeoDataFrame containing the shapefile data.
    """
    return gpd.read_file(boundary_pth)


def establish_connection_with_earth_engine(project_name):
    """
    Authenticate and initialize connection with Google Earth Engine.

    Args:
        project_name (str): Google Cloud project name for Earth Engine.
    """
    ee.Authenticate()
    ee.Initialize(project=project_name)
    print(ee.String('Connection with the Earth Engine servers established').getInfo())


def convert_shapefile_to_ee_geometry(boundary_path):
    """
    Converts a shapefile to an Earth Engine geometry object.

    Args:
        boundary_path (str): Path to the shapefile.

    Returns:
        ee.Geometry: An Earth Engine Geometry object representing the shapefile boundary.
    """
    gdf = read_shp_file(boundary_path)

    # Ensure the GeoDataFrame uses the correct coordinate reference system (WGS 84)
    if gdf.crs != 'EPSG:4326':
        gdf = gdf.to_crs('EPSG:4326')

    # Extract the first geometry from the GeoDataFrame
    geometry = gdf.geometry.iloc[0]

    # Convert the geometry to GeoJSON format
    boundary_geojson = mapping(geometry)

    # Create and return an Earth Engine Geometry from the GeoJSON
    return ee.Geometry(boundary_geojson)


def create_annual_landsat_median(start_date, end_date, ee_geometry, drive_folder, ee_file_name):
    """
    Export a median annual Landsat image (cloud-masked) to Google Drive using polygon geometry.
    """
    def maskLandsatClouds(image):
        qa = image.select('QA_PIXEL')
        cloud = 1 << 3
        shadow = 1 << 4
        mask = qa.bitwiseAnd(cloud).eq(0).And(qa.bitwiseAnd(shadow).eq(0))
        return image.updateMask(mask)

    collection = (
        ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
        .filterDate(start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
        .filterBounds(ee_geometry)
        .map(maskLandsatClouds)
    )

    median_image = collection.median().clip(ee_geometry)

    task = ee.batch.Export.image.toDrive(
        image=median_image,
        description=ee_file_name,
        folder=drive_folder,
        fileNamePrefix=ee_file_name,
        region=ee_geometry,
        scale=30,
        crs='EPSG:4326',
        maxPixels=1e13
    )
    task.start()

    print("Submitted task for polygon-based export.")

def request_landsat_data(config_file_path):
    """
    Request Landsat data export based on config parameters.

    Args:
        config_file_path (str): Path to the YAML configuration file.
    """
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    # Earth Engine fields
    project_name = config["earth_engine_info"]["project_name"]
    drive_folder = config["earth_engine_info"]["drive_folder"]

    # Data constraints
    boundary_path = config["boundary_information"]["boundary_path"]

    country_iso_code = config['country_iso']
    year = config["landsat_download"]["year"]
    ee_file_name = config["landsat_download"]["ee_file_name"]
    new_ee_file_name = f"{country_iso_code}_{ee_file_name}_{year}"

    # Establish connection and create tasks
    # establish_connection_with_earth_engine(project_name)
    start_date = datetime(year, 1, 1)
    end_date = datetime(year, 12, 31)
    # ee_bbox = convert_shapefile_to_ee_bbox(boundary_path)
    ee_geometry = convert_shapefile_to_ee_geometry(boundary_path)
    create_annual_landsat_median(start_date, end_date, ee_geometry, drive_folder, new_ee_file_name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process configuration file")
    parser.add_argument('config_file', type=str, help='Path to the configuration YAML file')
    args = parser.parse_args()

    request_landsat_data(args.config_file)  

