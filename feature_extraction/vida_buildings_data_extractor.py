import os
import pandas as pd
import geopandas as gpd
from shapely.validation import make_valid
from tqdm import tqdm

def process_buildings(buildings_gdf, source):
    """
    Process buildings data based on the source.

    Parameters:
        buildings_gdf (GeoDataFrame): Input GeoDataFrame with building data.
        source (str): The source of the building data ('google' or 'microsoft').

    Returns:
        GeoDataFrame: Processed data with valid geometries and area in km².
    """
    if source == 'google':
        query_str = "bf_source == 'google' and confidence >= 0.75"
    else:
        query_str = "bf_source == 'microsoft'"
        
    return (
        buildings_gdf
        .query(query_str)
        .assign(area_in_km=lambda df: df["area_in_meters"] / 1e6)
        .drop(columns="area_in_meters")
        .assign(geometry=lambda df: df['geometry'].apply(make_valid).buffer(0))
    )

def load_multiple_geojsons(directory):
    """
    Load and combine multiple GeoJSON files from a directory.

    Parameters:
        directory (str): Path to the directory containing GeoJSON files.

    Returns:
        GeoDataFrame: Combined GeoDataFrame from all GeoJSON files.
    """
    geodataframes = []
    for file in tqdm(os.listdir(directory), desc="Loading GeoJSON files"):
        if file.endswith('.geojson'):
            filepath = os.path.join(directory, file)
            gdf = gpd.read_file(filepath)
            geodataframes.append(gdf)
    
    print("Joining geodataframes together...")
    return pd.concat(geodataframes, ignore_index=True)


def calculate_building_metrics(boundary_gdf, open_buildings_gdf, microsoft_buildings_gdf, admin_level):
    # Estimate UTM CRS for area calculations
    projected_crs = boundary_gdf.estimate_utm_crs()
    boundary_gdf = boundary_gdf.to_crs(projected_crs)
    open_buildings_gdf = open_buildings_gdf.to_crs(projected_crs)
    microsoft_buildings_gdf = microsoft_buildings_gdf.to_crs(projected_crs)
    
    combined_buildings_gdf = pd.concat([open_buildings_gdf, microsoft_buildings_gdf], ignore_index=True)
    combined_buildings_gdf = combined_buildings_gdf.set_geometry('geometry')
    combined_buildings_gdf.sindex   # Create spatial index

    results = []
    
    # Spatial join once and group by boundary
    joined = gpd.sjoin(combined_buildings_gdf, boundary_gdf, predicate='within', how='inner')
    grouped = joined.groupby(f'ADM{admin_level}_PCODE')
    
    for pcode, group in tqdm(grouped, total=len(grouped), desc="Processing boundaries"):
        boundary = boundary_gdf[boundary_gdf[f'ADM{admin_level}_PCODE'] == pcode]
        boundary_area_km2 = boundary.geometry.area.iloc[0] / 1e6

        building_count = len(group)
        building_area = group["area_in_km"].sum()
        
        building_density = building_area / boundary_area_km2 if boundary_area_km2 > 0 else 0
        
        results.append({
            f"ADM{admin_level}_PT": boundary[f"ADM{admin_level}_PT"].iloc[0],
            f"ADM{admin_level}_PCODE": pcode,
            "building_count": building_count,
            "building_density_km2": building_density
        })

    return pd.DataFrame(results)

def extract_building_data_for_boundaries(boundary_gdf, buildings_directory, admin_level):
    """
    Extract and calculate building data metrics for defined boundaries.

    Parameters:
        admin_shp_path (str): File path to the administrative boundaries shapefile.
        buildings_directory (str): Directory path to the buildings GeoJSON files.

    Returns:
        DataFrame: Calculated metrics for each boundary.
    """
     
    print("Reading in buildings datasets. This will take some time...")
    buildings_gdf = load_multiple_geojsons(buildings_directory)
    print("Buildings datasets loaded. Beginning data extraction for admin boundaries")
    
    # Process building data for Google and Microsoft
    print("Separating google buildings from microsoft buildings..")
    google_buildings_gdf = process_buildings(buildings_gdf, 'google')
    microsoft_buildings_gdf = process_buildings(buildings_gdf, 'microsoft') 
    
    print("Starting extraction process..")

    # Calculate and return the metrics
    extracted_buildings = calculate_building_metrics(
        boundary_gdf, google_buildings_gdf, microsoft_buildings_gdf, admin_level)

    return extracted_buildings


if __name__ == "__main__":
    # Local testing purposes
    admin_shp_path = r"C:/Users/Sean O Heir/Documents/research/GNN-Census-Prediction/downloaded_data/boundaries/moz_admbnda_adm2_ine_20190607.shp"
    admin_gdf = gpd.read_file(admin_shp_path)
    buildings_dir = r"C:/Users/Sean O Heir/Documents/research/data/graph_data/buildings/2023"
    
    res = extract_building_data_for_boundaries(admin_gdf, buildings_dir, 2)
    
    # Save the results to a CSV file
    output_csv_path = r"C:/Users/Sean O Heir/Documents/research/data/graph_data/extracted_features/adm2_extracted_buildings.csv"
    res.to_csv(output_csv_path, index=False)
    
    print(f"Results saved to {output_csv_path}")
