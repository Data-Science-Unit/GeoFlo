
import ee
import yaml
import geopandas as gpd
from shapely.geometry import mapping

def read_shp_file(boundary_pth):
    """
    Reads a shapefile and returns a GeoDataFrame.

    Args:
        boundary_pth (str): Path to the shapefile.

    Returns:
        GeoDataFrame: A GeoDataFrame containing the shapefile data.
    """
    return gpd.read_file(boundary_pth)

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

def create_ee_geoms(boundaries_fpath, admin_level):    
    # ==== Load shapefile and convert to ee.FeatureCollection ====
    gdf = gpd.read_file(boundaries_fpath).to_crs("EPSG:4326")

    features = []
    for _, row in gdf.iterrows():
        geom = ee.Geometry(mapping(row["geometry"].simplify(tolerance=0.01)))
        properties = {
            f"ADM{admin_level}_PCODE": row[f"ADM{admin_level}_PCODE"]
        }
        features.append(ee.Feature(geom, properties))

    return ee.FeatureCollection(features)

def create_ntl_stats_task(drive_folder, country_iso_code, admin_level, year, ee_country_geom, feature_collection):

    # TODO include logic for years 
    if year >= 2022:
        prod_id = "NOAA/VIIRS/DNB/ANNUAL_V22"
    else:
        prod_id = "NOAA/VIIRS/DNB/ANNUAL_V21"
    image_collection = ee.ImageCollection(prod_id)
    avg_ntl_img = (
        image_collection
        .filterDate(f"{year}-01-01", f"{year + 1}-01-01")
        .first() # only one image per year, but still a list 
        .select('average_masked')
        .clip(ee_country_geom)
        )   
    
    # Combine the mean and standard deviation reducers.
    reducers = ee.Reducer.mean().combine(
        reducer2=ee.Reducer.stdDev(), sharedInputs=True
    )

    # Apply reduceRegions to calculate stats for each geometry
    ntl_stats_per_geom  = avg_ntl_img.reduceRegions(
        collection=feature_collection, reducer=reducers
    )

    task = ee.batch.Export.table.toDrive(
        collection=ntl_stats_per_geom,
        description=f'{country_iso_code}_adm{admin_level}_AnnualNTL_Stats',
        folder=drive_folder,
        fileFormat='CSV'
    )
    task.start()

def get_ntl_stats(config_file_path):
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    country_iso_code = config['country_iso']
    year = config['night_time_light_download']['year']
    admin_levels = config['night_time_light_download']['admin_levels']
    drive_folder = config['earth_engine_info']['drive_folder']
    country_level_path = config['boundary_information']['boundary_path']
    admin_level_path = config['boundary_information']['admin_level_path']

    ee_country_geom = convert_shapefile_to_ee_geometry(country_level_path)

    for admin_level in admin_levels:
        print(f"Creating google earth engine task: NTL statistics task for {country_iso_code}, admin level {admin_level}.")
        new_admin_level_path = admin_level_path.replace("adm1", f"adm{admin_level}")
        fc = create_ee_geoms(new_admin_level_path, admin_level)
        create_ntl_stats_task(drive_folder, country_iso_code, admin_level, year, ee_country_geom, fc)
        print(f"Task created and submitted.")
    print(f"All NTL stats tasks created and submitted.")