import pandas as pd
from pyproj import Transformer
from shapely.ops import transform
from feature_extraction.osm_data_extractor import calculate_utm_zone_epsg_code

def reproject_geometry(current_crs, new_crs, geometry):
    """
    Reproject a geometry from the current CRS to a new CRS.

    Args:
        current_crs (str or pyproj.CRS): The current coordinate reference system.
        new_crs (str or pyproj.CRS): The new coordinate reference system.
        geometry (shapely.geometry.base.BaseGeometry): The geometry to reproject.

    Returns:
        shapely.geometry.base.BaseGeometry: The transformed geometry.
    """
    transformer = Transformer.from_crs(current_crs, new_crs, always_xy=True)
    transformed_geometry = transform(transformer.transform, geometry)
    return transformed_geometry

def extract_admin_boundary_area_km2(admin_boundary_boundary_dataframe, admin_level):
    """
    Extract the area of administrative boundaries in square kilometers.

    Args:
        admin_boundary_boundary_dataframe (GeoDataFrame): DataFrame containing boundary geometries.
        admin_level (int): The administrative level to be analyzed.

    Returns:
        DataFrame: DataFrame with administrative boundary areas in km^2.
    """
    dataframe_crs = admin_boundary_boundary_dataframe.crs
    admin_boundary_areas_km2 = []

    for admin_boundary_geometry in admin_boundary_boundary_dataframe["geometry"]:
        admin_boundary_center_utm_zone_epsg_code = calculate_utm_zone_epsg_code(admin_boundary_geometry)
        admin_boundary_geometry_utm = reproject_geometry(
            dataframe_crs, 
            admin_boundary_center_utm_zone_epsg_code, 
            admin_boundary_geometry
        )
        admin_boundary_area_km2 = admin_boundary_geometry_utm.area / 1e6
        admin_boundary_areas_km2.append(admin_boundary_area_km2)

    area_df = pd.DataFrame({
        f"ADM{admin_level}_PT": admin_boundary_boundary_dataframe[f"ADM{admin_level}_PT"],
        f"ADM{admin_level}_PCODE": admin_boundary_boundary_dataframe[f"ADM{admin_level}_PCODE"]
    })

    # TODO: add km2 to name below
    area_df["admin_boundary_area"] = admin_boundary_areas_km2
    return area_df
