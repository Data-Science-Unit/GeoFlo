import ee 
import yaml
import geopandas as gpd
from shapely.geometry import mapping, shape
from datetime import datetime
import logging
import math

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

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
    Uses union of ALL geometries, not just the first one.

    Args:
        boundary_path (str): Path to the shapefile.

    Returns:
        ee.Geometry: An Earth Engine Geometry object representing the shapefile boundary.
    """
    gdf = read_shp_file(boundary_path)

    # Ensure the GeoDataFrame uses the correct coordinate reference system (WGS 84)
    if gdf.crs != 'EPSG:4326':
        gdf = gdf.to_crs('EPSG:4326')

    # Union ALL geometries
    logger.info(f"Country shapefile has {len(gdf)} geometries")
    union_geom = gdf.unary_union

    # Convert the geometry to GeoJSON format
    boundary_geojson = mapping(union_geom)

    # Create and return an Earth Engine Geometry from the GeoJSON
    return ee.Geometry(boundary_geojson)

def create_ee_geoms_batch(gdf_subset, admin_level, simplify_tolerance=None):
    """
    Create Earth Engine FeatureCollection from a subset of geodataframe.
    **CRITICAL FIX: Only includes the admin code column, not all columns**
    
    Args:
        gdf_subset: Subset of GeoDataFrame
        admin_level: Admin level number
        simplify_tolerance: Simplification tolerance in degrees (None = no simplification)
    """
    adm_code_col = f"ADM{admin_level}_PCODE"

    features = []
    problem_codes = []
    
    for idx, row in gdf_subset.iterrows():
        try:
            geom = row["geometry"]
            
            # Apply simplification if specified
            if simplify_tolerance is not None:
                geom = geom.simplify(tolerance=simplify_tolerance, preserve_topology=True)
                
                # Validate simplified geometry
                if not geom.is_valid or geom.is_empty:
                    logger.warning(f"Invalid geometry for {row[adm_code_col]}, using original")
                    geom = row["geometry"]
            
            ee_geom = ee.Geometry(mapping(geom))
            
            # **CRITICAL FIX: Only include the admin code, not all columns**
            properties = {
                adm_code_col: row[adm_code_col]
            }
            features.append(ee.Feature(ee_geom, properties))
            
        except Exception as e:
            logger.error(f"Failed to process {row[adm_code_col]}: {e}")
            problem_codes.append(row[adm_code_col])
    
    if problem_codes:
        logger.warning(f"Failed features: {problem_codes}")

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

def create_landsat_stats_task(gee_folder, country_iso_code, admin_level, year, 
                               feature_collection, batch_num=None):
    start_date = datetime(year, 1, 1)
    end_date = datetime(year, 12, 31)
    
    ls8 = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
    ls9 = ee.ImageCollection("LANDSAT/LC09/C02/T1_L2")
    combined = ls8.merge(ls9)

    # Filter by the feature collection's geometry instead of country geometry
    img_collection = (
        combined
        .filterDate(start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
        .filterBounds(feature_collection.geometry())  # Changed this line
        .map(maskLandsatClouds)
    )

    img_collection_with_indices = img_collection.map(addIndices)
    
    mean_indices = img_collection_with_indices.select(['NDVI','NDBI','NDWI']).mean()

    # Combine the mean and standard deviation reducers
    reducers = ee.Reducer.mean().combine(
        reducer2=ee.Reducer.stdDev(), sharedInputs=True
    )
    
    # Apply reduceRegions to calculate stats for each geometry
    stats_per_geom = mean_indices.reduceRegions(
        collection=feature_collection, 
        reducer=reducers, 
        scale=30
        # tileScale=4
    )

    # Create description with batch number if provided
    if batch_num is not None:
        description = f'{country_iso_code}_adm{admin_level}_LandsatStats_{year}_batch{batch_num}'
    else:
        description = f'{country_iso_code}_adm{admin_level}_LandsatStats_{year}'

    task = ee.batch.Export.table.toDrive(
        collection=stats_per_geom,
        description=description,
        # folder=gee_folder,
        fileFormat='CSV'
    )
    task.start()
    logger.info(f"  Task ID: {task.id}")
    return task

def get_landsat_stats_for_geometries(config_file_path, initial_batch_size=20):
    """
    Get Landsat stats with batching to avoid payload size limits.
    Automatically applies adaptive simplification and recursively splits batches.
    **UPDATED: Now uses geographic sorting to create spatially-proximate batches**

    Args:
        config_file_path: Path to config YAML
        initial_batch_size: Starting number of features per batch
    """
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    country_iso_code = config['country_iso']
    year = config['landsat_download']['year']
    admin_levels = config['landsat_download']['admin_levels']
    drive_folder = config['earth_engine_info']['drive_folder']
    # country_level_path = config['boundary_information']['boundary_path']
    admin_level_path = config['boundary_information']['admin_level_path']

    logger.info(f"Processing Landsat stats for {country_iso_code}, year {year}")
    logger.info(f"Admin levels: {admin_levels}")
    logger.info(f"Initial batch size: {initial_batch_size}")

    # ee_country_geom = convert_shapefile_to_ee_geometry(country_level_path)

    def get_simplify_tolerance(num_coords):
        """Adaptive simplification based on polygon complexity"""
        if num_coords < 1000:
            return None
        elif num_coords < 2500:
            return 0.001   # ~100 m
        elif num_coords < 5000:
            return 0.01   # ~100 m
        elif num_coords < 10000:
            return 0.01    # ~1 km
        else:
            return 0.05    # ~5 km

    tasks = []

    def submit_batch(gdf_batch, batch_name):
        # **CRITICAL FIX: Strip all columns except admin code and geometry**
        adm_code_col = f"ADM{admin_level}_PCODE"
        gdf_batch = gdf_batch[[adm_code_col, 'geometry']].copy()
        
        # **Calculate average coordinate count for adaptive simplification**
        avg_coords = gdf_batch.geometry.apply(
            lambda g: len(list(g.exterior.coords)) if g.geom_type == 'Polygon'
            else sum(len(list(p.exterior.coords)) for p in g.geoms) if g.geom_type == 'MultiPolygon'
            else 0
        ).mean()
        
        simplify_tolerance = get_simplify_tolerance(avg_coords)

        if simplify_tolerance:
            logger.info(f"  Geometries are complex (avg {avg_coords:.0f} coords), applying simplification tolerance={simplify_tolerance}")
        else:
            logger.info(f"  Geometries are simple (avg {avg_coords:.0f} coords), no simplification needed")

        # Create EE feature collection with adaptive simplification
        fc = create_ee_geoms_batch(gdf_batch, admin_level, simplify_tolerance)
        logger.info("Batch created. Creating task.")

        try:
            task = create_landsat_stats_task(
                drive_folder, country_iso_code, admin_level, year,
                fc, batch_num=batch_name
            )            
            tasks.append(task)
            logger.info("Task created. Submitting task...")
            logger.info(f"  ✓ Batch {batch_name} submitted")

        except ee.ee_exception.EEException as e:
            if "payload size exceeds" in str(e) and len(gdf_batch) > 1:
                logger.warning(f"  Batch {batch_name} too large, splitting recursively...")
                mid = len(gdf_batch) // 2
                submit_batch(gdf_batch.iloc[:mid], f"{batch_name}_1")
                submit_batch(gdf_batch.iloc[mid:], f"{batch_name}_2")
            else:
                raise

    for admin_level in admin_levels:
        logger.info(f"\n{'='*60}")
        logger.info(f"Processing admin level {admin_level}")
        logger.info(f"{'='*60}")

        new_admin_level_path = admin_level_path.replace("adm1", f"adm{admin_level}")
        logger.info(f"Shapefile: {new_admin_level_path}")

        gdf = gpd.read_file(new_admin_level_path).to_crs("EPSG:4326")
        
        # **NEW: Sort by centroid for spatial proximity**
        logger.info("Sorting geometries geographically...")
        # Project to Web Mercator for centroid calculation
        gdf_projected = gdf.to_crs("EPSG:3857")
        centroids = gdf_projected.geometry.centroid.to_crs("EPSG:4326")
        gdf['_centroid_lat'] = centroids.y
        gdf['_centroid_lon'] = centroids.x
        gdf = gdf.sort_values(['_centroid_lat', '_centroid_lon'], ascending=[False, True])
        gdf = gdf.drop(columns=['_centroid_lat', '_centroid_lon'])
        gdf = gdf.reset_index(drop=True)  # Reset index after sorting
        logger.info("Geometries sorted by latitude (N→S) then longitude (W→E)")
        
        adm_code_col = f"ADM{admin_level}_PCODE"
        if adm_code_col not in gdf.columns:
            logger.error(f"Column {adm_code_col} not found. Available: {gdf.columns.tolist()}")
            raise ValueError(f"Column {adm_code_col} not found")
        
        total_features = len(gdf)
        num_batches = math.ceil(total_features / initial_batch_size)

        logger.info(f"Total features: {total_features}")
        logger.info(f"Number of initial batches: {num_batches}")

        for batch_idx in range(num_batches):
            start_idx = batch_idx * initial_batch_size
            end_idx = min((batch_idx + 1) * initial_batch_size, total_features)
            gdf_batch = gdf.iloc[start_idx:end_idx]
            batch_name = f"{batch_idx + 1}"

            logger.info(f"\nBatch {batch_idx + 1}/{num_batches}: Features {start_idx} to {end_idx - 1}")
            submit_batch(gdf_batch, batch_name)

        logger.info(f"\n✓ All batches for admin level {admin_level} submitted ({len(tasks)} tasks)")

    logger.info(f"\n{'='*60}")
    logger.info(f"All Landsat tasks created and submitted")
    logger.info(f"Total tasks: {len(tasks)}")
    logger.info(f"Check: https://code.earthengine.google.com/tasks")
    logger.info(f"{'='*60}")
    
    return tasks


## ISSUE IS THAT THE PAYLOAD IS TOO BIG ## 
## NEED TO LOOK AT WHY THE PAYLOAD IS TOO BIG AND HOW TO REDUCE IT ## 