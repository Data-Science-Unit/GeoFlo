import yaml
import ee
import geopandas as gpd
from shapely.geometry import mapping

def establish_connection_with_earth_engine(project_name):
    """
    Authenticates and initializes a connection with Google Earth Engine.

    Args:
        project_name (str): The name of the Google Cloud project to use for authentication.
    """
    ee.Authenticate()
    ee.Initialize(project=project_name)
    print(ee.String('Connection with the Earth Engine servers established').getInfo())


def read_shp_file(boundary_pth):
    """
    Reads a shapefile and returns a GeoDataFrame.

    Args:
        boundary_pth (str): Path to the shapefile.

    Returns:
        GeoDataFrame: A GeoDataFrame containing the shapefile data.
    """
    return gpd.read_file(boundary_pth)


def convert_shapefile_to_ee_geometry(boundary_pth):
    """
    Converts a shapefile to an Earth Engine geometry object.

    Args:
        boundary_pth (str): Path to the shapefile.

    Returns:
        ee.Geometry: An Earth Engine Geometry object representing the shapefile boundary.
    """
    gdf = read_shp_file(boundary_pth)

    # Ensure the GeoDataFrame uses the correct coordinate reference system (WGS 84)
    if gdf.crs != 'EPSG:4326':
        gdf = gdf.to_crs('EPSG:4326')

    # Extract the first geometry from the GeoDataFrame
    geometry = gdf.geometry.iloc[0]

    # Convert the geometry to GeoJSON format
    boundary_geojson = mapping(geometry)

    # Create and return an Earth Engine Geometry from the GeoJSON
    return ee.Geometry(boundary_geojson)


def submit_ee_task(ee_project_name, country_iso, drive_folder, fname):
    establish_connection_with_earth_engine(ee_project_name)
    feature_collection_id = "projects/sat-io/open-datasets/VIDA_COMBINED/" + country_iso
    vida_buildings = ee.FeatureCollection(feature_collection_id)
    # Set export task to GeoJSON.
    print("Creating task to export buildings data to Google Drive")
    task = ee.batch.Export.table.toDrive(
        collection=vida_buildings,
        folder=drive_folder, 
        description=fname,
        fileFormat='GeoJSON'
    )
    # Start the task.
    task.start()
    print("Task submitted...")
    print(f"Exporting buildings data to Google Drive: {drive_folder}")


def get_vida_buildings_from_ee(config_file_path):
    """
    Main function that parses configuration and initiates Earth Engine data export.
    """
    # Load the configuration settings from the specified YAML file
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    project_name = config['earth_engine_info']['project_name']
    drive_folder = config['earth_engine_info']['drive_folder']

    country_iso = config['buildings_download']['country_iso']
    ee_file_name = config['buildings_download']['ee_file_name']

    submit_ee_task(project_name, country_iso, ee_file_name, drive_folder)


# TODO Add if __name__ == "__main__" section