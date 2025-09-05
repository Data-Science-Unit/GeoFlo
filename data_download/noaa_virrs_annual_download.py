import ee
import yaml
import geopandas as gpd
from shapely.geometry import mapping

def establish_connection_with_earth_engine(project_name):
    """
    Authenticates and initializes a connection with Google Earth Engine.

    Args:
        project_name (str): The name of the Google Cloud project to use for authentication.
    """
    try:
        ee.Initialize()
    except Exception as e:
        ee.Authenticate()
        ee.Initialize(project=project_name)
        print(ee.String('Connection with the Earth Engine servers established').getInfo())

def read_shp_file(boundary_path):
    """
    Reads a shapefile and returns a GeoDataFrame.

    Args:
        boundary_path (str): Path to the shapefile.

    Returns:
        GeoDataFrame: A GeoDataFrame containing the shapefile data.
    """
    return gpd.read_file(boundary_path)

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

def submit_ee_task(collection_id, year, ee_aoi, drive_folder, file_name):
    """
    Exports ESRI land cover data from Earth Engine to Google Drive.

    Args:
        collection_id (str): The ID of the Earth Engine ImageCollection.
        year (int): The year for which to retrieve land cover data.
        ee_aoi (ee.Geometry): The region of interest as an Earth Engine Geometry.
        drive_folder (str): The name of the Google Drive folder to export data to.
        file_name (str): The name of the file to be exported.
    """
    print("Gathering  NOAA VIIRS annual data from Google Earth Engine...")
    
    # Access and prepare the image collection
    data_to_request = (
        ee.ImageCollection(collection_id)
        .filterDate(f"{year}-01-01", f"{year + 1}-01-01")
        .first() # only one image per year, but still a list 
        .select('average_masked')
        .clip(ee_aoi)
    )
    
    print("Creating task to export data to Google Drive")
    task = ee.batch.Export.image.toDrive(
        image=data_to_request,
        description=file_name,
        folder=drive_folder,
        region=ee_aoi,
        scale=10,
        crs='EPSG:4326',
        maxPixels=1e13
    )
    task.start()
    
    print("Task submitted...")
    print(f"Exporting NOAA VIIRS annual data to Google Drive: {drive_folder}")


def request_ntl_data(config_file_path):
    """
    Main function that parses configuration and initiates Earth Engine data export.
    """
    # Load the configuration settings from the specified YAML file
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    # Extract configuration details
    # ee_project_name = config['earth_engine_info']['project_name']
    drive_folder = config['earth_engine_info']['drive_folder']

    boundary_path = config['boundary_information']['boundary_path']
    collection_id = config['night_time_light_download']['collection_id']

    country_iso_code = config['country_iso']
    year = config["night_time_light_download"]["year"]
    ee_file_name = config["night_time_light_download"]["file_name"]
    new_ee_file_name = f"{country_iso_code}_{ee_file_name}_{year}"
    
    # Establish connection to Earth Engine
    # establish_connection_with_earth_engine(ee_project_name)

    # Convert shapefile boundary to Earth Engine geometry
    boundary_ee = convert_shapefile_to_ee_geometry(boundary_path)

    # Submit task to export ESRI data to Google Drive
    submit_ee_task(
        collection_id, year, boundary_ee,
        drive_folder, new_ee_file_name
    )


if __name__ == "__main__":
    # Example usage
    config_file_path = r"C:\Users\Sean O Heir\Documents\research\config\download_config.yml"
    request_ntl_data(config_file_path)