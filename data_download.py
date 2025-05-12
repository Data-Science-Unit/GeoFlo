import argparse
import yaml
import data_download.land_class_download as land_class_download
import data_download.landsat_download as landsat_download
# import data_download.ntl_download as ntl_download
import data_download.noaa_virrs_annual_download as ntl_download
import data_download.osm_download as osm_download
import data_download.buildings_download as buildings_download

def download_data(config_file_path):

    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    # TODO add argument checking logic

    if config['land_cover_download']['download']:
        # submit task to earth engine to export land cover data to drive
        land_class_download.get_esri_data_from_ee(config_file_path)
    
    if config['buildings_download']['download']:
        # submit task to earth engine to export vida building footprints dataset
        buildings_download.get_vida_buildings_from_ee(config_file_path)
    
    if config['night_time_light_download']['download']:
        # NTL data 
        ntl_download.request_ntl_data(config_file_path)
    
    if config['landsat_download']['download']:
        # download landsat data for country
        landsat_download.download_landsat_data(config_file_path)
    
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