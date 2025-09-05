import ee
import yaml
import geopandas as gpd
from shapely.geometry import mapping

INDEX_LAND_CLASSES = {1: "Water", 2: "Trees", 4: "Flooded vegetation", 5: "Crops",
                      7: "Built Area", 8: "Bare ground", 9: "Snow/Ice", 11: "Rangeland"}
CLOUD_CLASS_ID = 10
COLLECTION_ID = "projects/sat-io/open-datasets/landcover/ESRI_Global-LULC_10m_TS"

def create_feature_collection(shapefile_path, admin_level):
    """Convert a shapefile into an Earth Engine FeatureCollection."""
    gdf = gpd.read_file(shapefile_path).to_crs("EPSG:4326")
    features = []
    for _, row in gdf.iterrows():
        geom = ee.Geometry(mapping(row["geometry"].simplify(tolerance=0.01)))
        props = {f"ADM{admin_level}_PCODE": row[f"ADM{admin_level}_PCODE"]}
        features.append(ee.Feature(geom, props))
    return ee.FeatureCollection(features)


def get_esri_landcover(year, region):
    """Load ESRI land cover mosaic for a given year and region."""
    return (
        ee.ImageCollection(COLLECTION_ID)
        .filterDate(f"{year}-01-01", f"{year}-12-31")
        .mosaic()
        .clip(region)
    )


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


def extract_landcover_ratios(shapefile_path, admin_level, year):
    """Main pipeline: extract ratios for all features in shapefile."""
    fc = create_feature_collection(shapefile_path, admin_level)
    region = fc.geometry().bounds()
    landcover_img = get_esri_landcover(year, region)

    fc_with_ratios = fc.map(lambda f: calculate_class_ratios(f, landcover_img))
    return fc_with_ratios


def export_to_drive(gee_folder, feature_collection, description):
    """Export FeatureCollection to Google Drive."""
    task = ee.batch.Export.table.toDrive(
        collection=feature_collection,
        description=description,
        folder=gee_folder,
        fileFormat="CSV"
    )
    task.start()
    print(f"Export task '{description}' started. Check Google Drive.")


def get_land_class_ratios_for_geometries(config_file_path):
    # Load the configuration settings from the specified YAML file
    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    country_iso_code = config['country_iso']
    year = config['land_class_download']['year']
    admin_levels = config['land_class_download']['admin_levels']
    drive_folder = config['earth_engine_info']['drive_folder']
    admin_level_path = config['boundary_information']['admin_level_path']
    
    for admin_level in admin_levels:
        print(f"Creating ESRI land class ratios task for {country_iso_code}, admin level {admin_level}.")
        new_admin_level_path = admin_level_path.replace("adm1", f"adm{admin_level}")
        fc_with_ratios = extract_landcover_ratios(new_admin_level_path, admin_level, year)
        export_to_drive(drive_folder, fc_with_ratios, description=f'{country_iso_code}_adm{admin_level}_LandCoverRatios')
        print(f"Tasks created and submitted.")
