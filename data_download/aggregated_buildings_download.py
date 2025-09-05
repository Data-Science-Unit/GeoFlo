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


def create_buildings_tasks(shapefile_path, country_iso, admin_level, fname, drive_folder):
    
    # ==== Load shapefile and convert to ee.FeatureCollection ====
    gdf = gpd.read_file(shapefile_path).to_crs("EPSG:4326")

    features = []
    for _, row in gdf.iterrows():
        geom = ee.Geometry(mapping(row["geometry"].simplify(tolerance=0.01)))
        properties = {
            f"ADM{admin_level}_PCODE": row[f"ADM{admin_level}_PCODE"]
        }
        features.append(ee.Feature(geom, properties))

    fc = ee.FeatureCollection(features)

    # ==== Load VIDA buildings dataset ====
    buildings_all = ee.FeatureCollection("projects/sat-io/open-datasets/VIDA_COMBINED/" + country_iso)

    # Google buildings with confidence filter
    google_buildings = buildings_all.filter(ee.Filter.eq("bf_source", "google")) \
                                .filter(ee.Filter.gte("confidence", 0.75))

    # Microsoft buildings without confidence filter
    microsoft_buildings = buildings_all.filter(ee.Filter.eq("bf_source", "microsoft"))

    # Merge both filtered collections
    buildings = google_buildings.merge(microsoft_buildings)

    # ==== Chunk the feature collection ====
    def chunks(collection, chunk_size):
        count = collection.size().getInfo()
        for i in range(0, count, chunk_size):
            yield collection.toList(chunk_size, i)

    batch_size = 50
    batches = list(chunks(fc, batch_size))

    # ==== Compute building metrics per polygon ====
    for index, batch in enumerate(batches):
        batch_fc = ee.FeatureCollection(batch)

        def summarize_buildings(feature):
            geom = feature.geometry()
            buildings_in = buildings.filterBounds(geom)
            building_count = buildings_in.size()
            total_area = buildings_in.aggregate_sum("area_in_meters")
            return feature.set({
                "building_count": building_count,
                "building_area_m2": total_area
            })

        summarized = batch_fc.map(summarize_buildings)

        # ==== Export to Drive ====
        task = ee.batch.Export.table.toDrive(
            collection=summarized,
            description=f"{fname}_batch_{index}",
            folder=drive_folder,
            fileNamePrefix=f"{fname}_batch_{index}",
            fileFormat="CSV"
        )
        task.start()
        print(f"Export task for batch {index} started.")

def get_vida_buildings_from_ee(config_file_path):
    """
    Main function that parses configuration and initiates Earth Engine data export.
    """
    # Load the configuration settings from the specified YAML file
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    ee_project_name = config['earth_engine_info']['project_name']
    drive_folder = config['earth_engine_info']['drive_folder']
    admin_level_path = config['boundary_information']['admin_level_path']
    base_file_name = config['buildings_download']['ee_file_name']
    country_iso_code = config['country_iso']
    admin_levels = config['buildings_download']['admin_levels']

    # Establish connection to Earth Engine
    # establish_connection_with_earth_engine(ee_project_name)

    for admin_level in admin_levels:
        print(f"Creating tasks for {country_iso_code}, admin level {admin_level}.")
        # create file name 
        fname = f"{country_iso_code}_adm{admin_level}_{base_file_name}"
        # get boundary path
        new_admin_level_path = admin_level_path.replace("adm1", f"adm{admin_level}")
        # Submit task to export ESRI data to Google Drive
        create_buildings_tasks(
            new_admin_level_path, country_iso_code, admin_level, fname, drive_folder
        )
        print(f"Tasks created and submitted.")

# (shapefile_path, fname, drive_folder)
# # ==== CONFIGURATION ====
# shapefile_path = r"C:/Users/Sean O Heir/Documents/research/data/ethiopia/boundaries/eth_admbnda_adm3_csa_bofedb_2021.shp"
# drive_folder = "earthengine"
# export_description = "ETH-adm3-buildings_combined"
# country_iso = 'ETH'
