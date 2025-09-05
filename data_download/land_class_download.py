import ee
import geopandas as gpd
from shapely.geometry import mapping
import yaml


def establish_connection_with_earth_engine(project_name):
    """
    Authenticates and initializes a connection with Google Earth Engine.

    Args:
        project_name (str): The name of the Google Cloud project to use for authentication.
    """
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
    print("Gathering land cover data from Google Earth Engine...")
    
    # Access and prepare the image collection
    esri_data = (
        ee.ImageCollection(collection_id)
        .filterDate(f'{year}-01-01', f'{year}-12-31')
        .mosaic()
        .clip(ee_aoi)
    )
    
    print("Creating task to export data to Google Drive")
    task = ee.batch.Export.image.toDrive(
        image=esri_data,
        description=file_name,
        folder=drive_folder,
        region=ee_aoi,
        scale=10,
        crs='EPSG:4326',
        maxPixels=1e13
    )
    task.start()
    
    print("Task submitted...")
    print(f"Exporting land cover data to Google Drive: {drive_folder}")


def get_esri_data_from_ee(config_file_path):
    """
    Main function that parses configuration and initiates Earth Engine data export.
    """
    # Load the configuration settings from the specified YAML file
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    # Extract configuration details
    ee_project_name = config['earth_engine_info']['project_name']
    drive_folder = config['earth_engine_info']['drive_folder']
    boundary_path = config['boundary_information']['boundary_path']
    collection_id = config['land_cover_download']['collection_id']
    ee_file_name = config['land_cover_download']['file_name']
    year = config['land_cover_download']['year']
    country_iso_code = config['country_iso']
    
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
    config_file_path = r"C:\Users\Sean O Heir\Documents\research\GNN-Census-Prediction\data_processing\config\download_config.yml"
    get_esri_data_from_ee(config_file_path)