import rasterio
from rasterio.mask import mask
from shapely.geometry import box

class TIFTile:
    """
    Class representing a TIF tile
    """
    
    def __init__(self, tif_file_path):
        """
        TIF tile class constructor
        :param tif_file_path: Path of the TIF file
        """
        with rasterio.open(tif_file_path) as tif_file:
            self.bounding_box = box(*tif_file.bounds)
            self.crs = tif_file.crs
            # self.nodata = 0

        self.tif_file_path = tif_file_path

    def clip(self, polygon):
        """
        Function for extracting data from a TIF file within a specific geometry.
        :param polygon: Geometry of the specific region, defined as a shapely Polygon
        :return: An array containing the values that fall within the specified geometry shape
        """
        with rasterio.open(self.tif_file_path ) as tif_file:
            polygon_geojson = polygon.__geo_interface__
            extracted_data, _ = mask(tif_file, [polygon_geojson], crop=True)
            # Remove the masked/no data values
            extracted_data = extracted_data[extracted_data != tif_file.nodata]

        return extracted_data

    def intersects_with_polygon(self, polygon):
        """
        Function to check whether the tile intersects with the specified polygon
        :param polygon: Geometry of the specific region, defined as a shapely Polygon
        :return: True if the tile intersects with the polygon, False - otherwise
        """
        return self.bounding_box.intersects(polygon)


class TIFBandTile(TIFTile):

    def __init__(self, tif_file_path, band_name, tile_identifier):
        self.band_name = band_name
        self.tile_identifier = tile_identifier
        super().__init__(tif_file_path)