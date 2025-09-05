import ee 
import yaml
import geopandas as gpd
from shapely.geometry import mapping
from datetime import datetime

def establish_connection_with_earth_engine(project_name):
    """
    Authenticate and initialize connection with Google Earth Engine.

    Args:
        project_name (str): Google Cloud project name for Earth Engine.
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


def maskLandsatClouds(image):
    qa = image.select('QA_PIXEL')
    cloud = 1 << 3
    shadow = 1 << 4
    mask = qa.bitwiseAnd(cloud).eq(0).And(qa.bitwiseAnd(shadow).eq(0))
    return image.updateMask(mask)

def addIndices(image):
    ndvi = image.normalizedDifference(['SR_B5', 'SR_B4']).rename('NDVI')
    ndbi = image.normalizedDifference(['SR_B6', 'SR_B5']).rename('NDBI')
    ndwi = image.normalizedDifference(['SR_B3', 'SR_B5']).rename('NDWI')  
    return image.addBands([ndvi, ndbi, ndwi])

def create_landsat_stats_task(gee_folder, country_iso_code, admin_level, year, country_geom, feature_collection):
    start_date = datetime(year, 1, 1)
    end_date = datetime(year, 12, 31)
    
    ls8 = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
    ls9 = ee.ImageCollection("LANDSAT/LC09/C02/T1_L2")
    combined = ls8.merge(ls9)

    img_collection = (
        combined
        .filterDate(start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
        .filterBounds(country_geom)
        .map(maskLandsatClouds)
    )

    img_collection_with_indices = img_collection.map(addIndices)
    
    mean_indices = img_collection_with_indices.select(['NDVI','NDBI','NDWI']).mean()

    # Combine the mean and standard deviation reducers.
    reducers = ee.Reducer.mean().combine(
        reducer2=ee.Reducer.stdDev(), sharedInputs=True
    )
    
    # Apply reduceRegions to calculate stats for each geometry
    stats_per_geom  = mean_indices.reduceRegions(
        collection=feature_collection, reducer=reducers, scale=30
    )

    task = ee.batch.Export.table.toDrive(
        collection=stats_per_geom,
        description=f'{country_iso_code}_adm{admin_level}_LandsatStats',
        folder=gee_folder,
        fileFormat='CSV'
    )
    task.start()


def get_landsat_stats_for_geometries(config_file_path):
    # Load the configuration settings from the specified YAML file
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    country_iso_code = config['country_iso']
    year = config['landsat_download']['year']
    admin_levels = config['landsat_download']['admin_levels']
    drive_folder = config['earth_engine_info']['drive_folder']
    country_level_path = config['boundary_information']['boundary_path']
    admin_level_path = config['boundary_information']['admin_level_path']
    
    ee_country_geom = convert_shapefile_to_ee_geometry(country_level_path)

    for admin_level in admin_levels:
        print(f"Creating Landsat statistics task for {country_iso_code}, admin level {admin_level}.")
        new_admin_level_path = admin_level_path.replace("adm1", f"adm{admin_level}")
        fc = create_ee_geoms(new_admin_level_path, admin_level)
        # create task to get landsat stats for each admin geom in level specified
        create_landsat_stats_task(
            drive_folder, country_iso_code, admin_level, year, ee_country_geom, fc)
        print(f"Tasks created and submitted.")
