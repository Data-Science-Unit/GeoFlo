import ee
import yaml
import argparse
import logging
from datetime import datetime
import data_download.get_landsat_stats as landsat_download
import data_download.get_esri_land_class_ratios as land_class_download
import data_download.get_ntl_stats as ntl_download
import data_download.aggregated_buildings_download as buildings_download
import data_download.osm_download as osm_download
from utils.boundary_fix import fix_and_save_boundary_files

# Set up logging configuration
_log_filename = f'geoflo_download_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
_file_handler = logging.FileHandler(_log_filename, mode='w', delay=False)
_file_handler.setLevel(logging.INFO)
_stream_handler = logging.StreamHandler()
_stream_handler.setLevel(logging.INFO)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[_file_handler, _stream_handler]
)
logger = logging.getLogger(__name__)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[_file_handler, _stream_handler]
)

def establish_connection_with_earth_engine(project_name):
    """
    Authenticate and initialize connection with Google Earth Engine.

    Args:
        project_name (str): Google Cloud project name for Earth Engine.
    """
    logger.info("=" * 80)
    logger.info("ESTABLISHING EARTH ENGINE CONNECTION")
    logger.info("=" * 80)
    logger.info(f"Project name: {project_name}")
    
    try:
        ee.Authenticate()
        logger.info("✓ Earth Engine authentication successful")
        
        ee.Initialize(project=project_name)
        logger.info("✓ Earth Engine initialization successful")
        
        # Verify connection
        test_result = ee.String('Connection established').getInfo()
        logger.info(f"✓ Connection verified: {test_result}")
        
    except Exception as e:
        logger.error(f"✗ Failed to establish Earth Engine connection: {e}")
        raise

def download_data(config_file_path):
    """
    Main function to orchestrate all data downloads based on config file.
    
    Args:
        config_file_path (str): Path to YAML configuration file
    """
    logger.info("=" * 80)
    logger.info("GEOFLO DATA DOWNLOAD PIPELINE STARTED")
    logger.info("=" * 80)
    logger.info(f"Configuration file: {config_file_path}")
    logger.info(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Load configuration
    try:
        with open(config_file_path, 'r') as file:
            config = yaml.safe_load(file)
        logger.info("✓ Configuration file loaded successfully")
    except FileNotFoundError:
        logger.error(f"✗ Configuration file not found: {config_file_path}")
        raise
    except yaml.YAMLError as e:
        logger.error(f"✗ Error parsing YAML configuration: {e}")
        raise

    config, config_file_path = fix_and_save_boundary_files(config, config_file_path)
    
    # Log key configuration details
    country_iso = config.get('country_iso', 'Unknown')
    logger.info(f"Country ISO code: {country_iso}")
    
    # Track which downloads are enabled
    downloads_enabled = []
    if config.get('landsat_download', {}).get('download', False):
        downloads_enabled.append('Landsat')
    if config.get('land_class_download', {}).get('download', False):
        downloads_enabled.append('Land Cover')
    if config.get('buildings_download', {}).get('download', False):
        downloads_enabled.append('Buildings')
    if config.get('night_time_light_download', {}).get('download', False):
        downloads_enabled.append('Night Time Lights')
    if config.get('osm_download', {}).get('download', False):
        downloads_enabled.append('OSM')
    
    logger.info(f"Downloads enabled: {', '.join(downloads_enabled) if downloads_enabled else 'None'}")
    
    if not downloads_enabled:
        logger.warning("⚠ No downloads are enabled in configuration file")
        return
    
    # Establish Earth Engine connection
    project_name = config["earth_engine_info"]["project_name"]
    establish_connection_with_earth_engine(project_name)
    
    # Track successful and failed downloads
    successful_downloads = []
    failed_downloads = []
    
    # Landsat Download
    if config['landsat_download']['download']:
        # logger.info("\n" + "=" * 80)
        logger.info("=" * 80)
        logger.info("STARTING LANDSAT DOWNLOAD")
        logger.info("=" * 80)
        try:
            year = config['landsat_download'].get('year', 'Not specified')
            admin_levels = config['landsat_download'].get('admin_levels', [])
            logger.info(f"Year: {year}")
            logger.info(f"Admin levels: {admin_levels}")
            
            landsat_download.get_landsat_stats_for_geometries(config_file_path, initial_batch_size=100)
            successful_downloads.append('Landsat')
            logger.info("✓ Landsat download tasks submitted successfully")
        except Exception as e:
            failed_downloads.append(('Landsat', str(e)))
            logger.error(f"✗ Landsat download failed: {e}", exc_info=True)
    
    # Land Class Download
    if config['land_class_download']['download']:
        # logger.info("\n" + "=" * 80)
        logger.info("=" * 80)
        logger.info("STARTING LAND COVER CLASSIFICATION DOWNLOAD")
        logger.info("=" * 80)
        try:
            year = config['land_class_download'].get('year', 'Not specified')
            admin_levels = config['land_class_download'].get('admin_levels', [])
            logger.info(f"Year: {year}")
            logger.info(f"Admin levels: {admin_levels}")
            
            land_class_download.get_land_class_ratios_for_geometries(config_file_path, initial_batch_size=100)
            successful_downloads.append('Land Cover')
            logger.info("✓ Land cover download tasks submitted successfully")
        except Exception as e:
            failed_downloads.append(('Land Cover', str(e)))
            logger.error(f"✗ Land cover download failed: {e}", exc_info=True)
    
    # Buildings Download
    if config['buildings_download']['download']:
        logger.info("=" * 80)
        logger.info("STARTING BUILDINGS FOOTPRINT DOWNLOAD")
        logger.info("=" * 80)
        try:
            admin_levels = config['buildings_download'].get('admin_levels', [])
            logger.info(f"Admin levels: {admin_levels}")
            
            buildings_download.get_vida_buildings_for_geometries(config_file_path, initial_batch_size=100)
            successful_downloads.append('Buildings')
            logger.info("✓ Buildings download tasks submitted successfully")
        except Exception as e:
            failed_downloads.append(('Buildings', str(e)))
            logger.error(f"✗ Buildings download failed: {e}", exc_info=True)
    
    # Night Time Lights Download
    if config['night_time_light_download']['download']:
        # logger.info("\n" + "=" * 80)
        logger.info("=" * 80)
        logger.info("STARTING NIGHT TIME LIGHTS DOWNLOAD")
        logger.info("=" * 80)
        try:
            year = config['night_time_light_download'].get('year', 'Not specified')
            admin_levels = config['night_time_light_download'].get('admin_levels', [])
            logger.info(f"Year: {year}")
            logger.info(f"Admin levels: {admin_levels}")
            
            ntl_download.get_ntl_stats_for_geometries(config_file_path, initial_batch_size=100)
            successful_downloads.append('Night Time Lights')
            logger.info("✓ Night time lights download tasks submitted successfully")
        except Exception as e:
            failed_downloads.append(('Night Time Lights', str(e)))
            logger.error(f"✗ Night time lights download failed: {e}", exc_info=True)
    
    # OSM Download
    if config['osm_download']['download']:
        logger.info("=" * 80)
        logger.info("STARTING OPENSTREETMAP DOWNLOAD")
        logger.info("=" * 80)
        try:
            admin_levels = config['osm_download'].get('admin_levels', [])
            logger.info(f"Admin levels: {admin_levels}")
            
            osm_download.download_osm_data(config_file_path)
            successful_downloads.append('OSM')
            logger.info("✓ OSM download completed successfully")
        except Exception as e:
            failed_downloads.append(('OSM', str(e)))
            logger.error(f"✗ OSM download failed: {e}", exc_info=True)
    
    # Final Summary
    logger.info("=" * 80)
    logger.info("GEOFLO DOWNLOAD PIPELINE SUMMARY")
    logger.info("=" * 80)
    logger.info(f"End time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Country: {country_iso}")
    logger.info(f"Successful downloads: {len(successful_downloads)}/{len(downloads_enabled)}")
    
    if successful_downloads:
        logger.info("✓ Completed successfully:")
        for download in successful_downloads:
            logger.info(f"  • {download}")
    
    if failed_downloads:
        logger.warning(f"✗ Failed downloads: {len(failed_downloads)}")
        for download_name, error in failed_downloads:
            logger.warning(f"  • {download_name}: {error}")
    
    if not failed_downloads:
        logger.info("✓ All downloads completed successfully!")
        logger.info("Check Google Earth Engine Tasks: https://code.earthengine.google.com/tasks")
    else:
        logger.warning("⚠ Some downloads failed. Check logs for details.")
    
    logger.info("=" * 80)


if __name__ == "__main__":
    # Set up argument parser for managing command-line inputs
    parser = argparse.ArgumentParser(
        description="GeoFlo Data Download Pipeline - Download geospatial data for poverty prediction"
    )
    parser.add_argument(
        'config_file', 
        type=str,
        help='Path to the configuration YAML file'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging (DEBUG level)'
    )
    
    # Parse the command-line arguments
    args = parser.parse_args()
    
    # Set log level based on verbose flag
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Verbose logging enabled")
    
    try:
        download_data(args.config_file)
    except Exception as e:
        logger.critical(f"Pipeline failed with critical error: {e}", exc_info=True)
        exit(1)