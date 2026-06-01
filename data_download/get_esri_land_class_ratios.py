import ee
import yaml
import geopandas as gpd
from shapely.geometry import mapping
from shapely.geometry import mapping
import logging
import math

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

INDEX_LAND_CLASSES = {1: "Water", 2: "Trees", 4: "Flooded vegetation", 5: "Crops",
                      7: "Built Area", 8: "Bare ground", 9: "Snow/Ice", 11: "Rangeland"}
CLOUD_CLASS_ID = 10
COLLECTION_ID = "projects/sat-io/open-datasets/landcover/ESRI_Global-LULC_10m_TS"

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


def calculate_class_ratios(feature, landcover_img):
    """Calculate land cover class ratios for a given feature."""
    cloud_mask = landcover_img.neq(CLOUD_CLASS_ID)
    masked_img = landcover_img.updateMask(cloud_mask)

    counts = masked_img.reduceRegion(
        reducer=ee.Reducer.frequencyHistogram(),
        geometry=feature.geometry(),
        scale=10,
        maxPixels=1e12
    )

    histogram = ee.Dictionary(counts.get('b1'))  # TODO check if this is right
    total_pixels = ee.Number(histogram.values().reduce(ee.Reducer.sum()))

    ratios = {
        name: ee.Number(histogram.get(str(class_id), 0)).divide(total_pixels)
        for class_id, name in INDEX_LAND_CLASSES.items()
    }

    return feature.set(ratios)


def create_esri_task(gee_folder, country_iso_code, admin_level, year, 
                               feature_collection, batch_num=None):
    
    landcover_img = (
        ee.ImageCollection(COLLECTION_ID)
        .filterDate(f"{year}-01-01", f"{year}-12-31")
        .mosaic()
        .clip(feature_collection.geometry())
    )

    # extract_landcover_ratios
    fc_with_ratios = feature_collection.map(lambda f: calculate_class_ratios(f, landcover_img))

    # Create description with batch number if provided
    if batch_num is not None:
        description = f'{country_iso_code}_adm{admin_level}_LandCoverRatios_{year}_batch{batch_num}'
    else:
        description = f'{country_iso_code}_adm{admin_level}_LandCoverRatios_{year}'

    task = ee.batch.Export.table.toDrive(
        collection=fc_with_ratios,
        description=description,
        # folder=gee_folder,
        fileFormat="CSV"
    )
    task.start()
    logger.info(f"  Task ID: {task.id}")
    return task 


def get_land_class_ratios_for_geometries(config_file_path, initial_batch_size=20):
    # Load the configuration settings from the specified YAML file
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    country_iso_code = config['country_iso']
    year = config['land_class_download']['year']
    admin_levels = config['land_class_download']['admin_levels']
    drive_folder = config['earth_engine_info']['drive_folder']
    admin_level_path = config['boundary_information']['admin_level_path']

    logger.info(f"Creating GEE tasks for ESRI LULC stats for {country_iso_code}, year {year}")
    logger.info(f"Admin levels: {admin_levels}")
    logger.info(f"Initial batch size: {initial_batch_size}")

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
            task = create_esri_task(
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
        # print(f"Creating ESRI land class ratios task for {country_iso_code}, admin level {admin_level}.")
        logger.info(f"{'='*60}")
        logger.info(f"Processing admin level {admin_level}")
        logger.info(f"{'='*60}")

        new_admin_level_path = admin_level_path.replace("adm1", f"adm{admin_level}")
        logger.info(f"Shapefile: {new_admin_level_path}")

        gdf = gpd.read_file(new_admin_level_path).to_crs("EPSG:4326")
        
        # **NEW: Sort by centroid for spatial proximity**
        logger.info("Sorting geometries geographically...")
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
    logger.info(f"All GEE tasks created for ESRI LULC stats for {country_iso_code}, year {year}")
    logger.info(f"{'='*60}")

    return tasks
