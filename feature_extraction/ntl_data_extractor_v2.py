import os
import rasterio
from rasterio.mask import mask
import numpy as np
import pandas as pd

def calculate_median_for_geom(raster, geom):
    """Calculate the median NTL value for a given geometry if it intersects with the raster."""
    
    # Check if the bounding boxes intersect
    geom_bounds = geom['geometry'].bounds
    raster_bounds = raster.bounds
    if (raster_bounds[0] < geom_bounds[2] and
        raster_bounds[2] > geom_bounds[0] and
        raster_bounds[1] < geom_bounds[3] and
        raster_bounds[3] > geom_bounds[1]):
        
        try:
            out_image, _ = mask(raster, [geom['geometry']], crop=True)
            values = np.array(out_image[0])  # Convert to NumPy array
            values = values[values != raster.nodata]  # Remove no-data values
            return np.median(values) if len(values) > 0 else None
        except ValueError:
            return None
    else:
        return None

def calculate_medians_for_raster(file, vector, admin_level):
    """Calculate median NTL values for each geometry in the vector given a raster file."""
    
    with rasterio.open(file) as src:
        results = []
        for _, row in vector.iterrows():
            median_value = calculate_median_for_geom(src, row)
            if median_value is not None:
                results.append({
                    f"ADM{admin_level}_PCODE": row[f'ADM{admin_level}_PCODE'],
                    f"ADM{admin_level}_PT": row[f'ADM{admin_level}_PT'],
                    'median_ntl': median_value})
    return results

def extract_ntl_data_for_boundaries(ntl_dir, admin_boundaries_gdf, admin_level):
    """Extract and aggregate NTL data for administrative boundaries."""
    
    ntl_file_paths = [os.path.join(ntl_dir, file) for file in os.listdir(ntl_dir)]

    # Calculate median NTL for each raster and geometry
    all_results = []
    for raster_file in ntl_file_paths:
        results = calculate_medians_for_raster(raster_file, admin_boundaries_gdf, admin_level)
        all_results.extend(results)

    # Combine results and handle multiple raster contributions
    df_results = pd.DataFrame(all_results)

    # Group by PCODE and calculate the overall median NTL
    final_results = df_results.groupby(
        [f"ADM{admin_level}_PCODE", f"ADM{admin_level}_PT"]
    )['median_ntl'].agg(np.median).reset_index()

    return final_results

if __name__ == "__main__":
    # Example usage (to be adjusted as needed)
    admin_boundaries_gdf = ...  # Replace with actual GeoDataFrame
    admin_level = ...  # Specify the administrative level
    ntl_dir = 'path_to_ntl_rasters'  # Directory containing NTL raster files
    
    results = extract_ntl_data_for_boundaries(ntl_dir, admin_boundaries_gdf, admin_level)
    print(results)
