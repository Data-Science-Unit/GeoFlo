import ee
import yaml
import argparse
import data_download.get_esri_land_class_ratios as land_class_download
import data_download.get_landsat_stats as landsat_download
import data_download.get_ntl_stats as ntl_download
import data_download.osm_download as osm_download
import data_download.aggregated_buildings_download as buildings_download

def establish_connection_with_earth_engine(project_name):
    """
    Authenticate and initialize connection with Google Earth Engine.

    Args:
        project_name (str): Google Cloud project name for Earth Engine.
    """
    ee.Authenticate()
    ee.Initialize(project=project_name)
    print(ee.String('Connection with the Earth Engine servers established').getInfo())

def download_data(config_file_path):

    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    project_name = config["earth_engine_info"]["project_name"]
    establish_connection_with_earth_engine(project_name)

    # TODO add argument checking logic

    if config['landsat_download']['download']:
        # download landsat data for country
        landsat_download.get_landsat_stats_for_geometries(config_file_path)

    if config['land_class_download']['download']:
        # submit task to earth engine to export land cover data to drive
        land_class_download.get_land_class_ratios_for_geometries(config_file_path)
    
    if config['buildings_download']['download']:
        # submit task to earth engine to export vida building footprints dataset
        buildings_download.get_vida_buildings_from_ee(config_file_path)
    
    if config['night_time_light_download']['download']:
        ntl_download.get_ntl_stats(config_file_path)
    
    if config['osm_download']['download']:
        # OSM data 
        osm_download.download_osm_data(config_file_path)


if __name__ == "__main__":
    # Set up argument parser for managing command-line inputs
    parser = argparse.ArgumentParser(description="Process configuration file")
    parser.add_argument('config_file', type=str,
                        help='Path to the configuration YAML file')
    
    # Parse the command-line arguments
    args = parser.parse_args()

    download_data(args.config_file)