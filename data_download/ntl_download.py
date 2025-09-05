import argparse
import yaml
from datetime import datetime, timedelta
import calendar
import ee
import ee.batch
import geopandas as gpd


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


def convert_shapefile_to_ee_bbox(boundary_pth):
    """
    Converts a shapefile to an Earth Engine geometry object of the bounding box.

    Args:
        boundary_pth (str): Path to the shapefile.

    Returns:
        ee.Geometry: An Earth Engine Geometry object representing the shapefile's bounding box.
    """
    gdf = read_shp_file(boundary_pth)

    # Ensure GeoDataFrame uses WGS 84 coordinate reference system
    if gdf.crs != 'EPSG:4326':
        gdf = gdf.to_crs('EPSG:4326')

    # Extract the first geometry and its bounding box
    geometry = gdf.geometry.iloc[0]
    bbox = geometry.bounds

    # Create a bounding box polygon
    bbox_polygon = ee.Geometry.Rectangle([bbox[0], bbox[1], bbox[2], bbox[3]])

    return bbox_polygon


def create_ee_tasks(start_date, end_date, ee_bbox, drive_folder, ee_file_name):
    """
    Create and submit Earth Engine export tasks.

    Args:
        start_date (datetime): Start date of data export.
        end_date (datetime): End date of data export.
        ee_bbox (ee.Geometry): Bounding box for export region.
        drive_folder (str): Google Drive folder for exports.
        ee_file_name (str): Base name for exported files.
    """
    image_collection = ee.ImageCollection("NOAA/VIIRS/001/VNP46A1")
    ee_start_date = ee.Date(start_date.strftime("%Y-%m-%d"))
    ee_end_date = ee.Date(end_date.strftime("%Y-%m-%d"))

    collection = (
        image_collection.filterDate(ee_start_date, ee_end_date).filterBounds(ee_bbox)
    )
    collection_size = collection.size().getInfo()
    collection_list = collection.toList(collection.size())

    ntl_bands = ["QF_Cloud_Mask", "DNB_At_Sensor_Radiance_500m", "QF_DNB"]

    print("Creating tasks to export data to Google Drive")
    for i in range(collection_size):
        task = ee.batch.Export.image.toDrive(
            image=ee.Image(collection_list.get(i)).select(ntl_bands).clip(ee_bbox).toInt32(),
            crs='EPSG:4326',
            scale=500,
            folder=drive_folder,
            description=f"{ee_file_name}_{i+1}"
        ) 
        task.start()
    print("Tasks submitted...")
    print(f"Exporting NTL to Google Drive: {drive_folder}")


def request_ntl_data(config_file_path):
    """
    Request night-time light data export based on config parameters.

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
    year = config["night_time_light_download"]["year"]
    month = config["night_time_light_download"]["month"]
    ee_file_name = config["night_time_light_download"]["ee_file_name"]
    new_ee_file_name = f"{country_iso_code}_{ee_file_name}_{year}"

    # Establish connection and create tasks
    # establish_connection_with_earth_engine(project_name)
    start_date, end_date = create_date_range(year, month)
    ee_bbox = convert_shapefile_to_ee_bbox(boundary_path)
    create_ee_tasks(start_date, end_date, ee_bbox, drive_folder, new_ee_file_name)


if __name__ == "__main__":
    # Set up argument parser for managing command-line inputs
    parser = argparse.ArgumentParser(description="Process configuration file")
    parser.add_argument('config_file', type=str, help='Path to the configuration YAML file')
    
    # Parse the command-line arguments
    args = parser.parse_args()

    request_ntl_data(args.config_file)
