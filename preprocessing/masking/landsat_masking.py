import rasterio
import os
import numpy as np
from tqdm import tqdm

QA_PIXEL_EXCLUSION_VALUES = [22280, 23888,  24344, 24472, 55052]
QA_AEROSOL_EXCLUSION_VALUES = [192, 194, 196, 224, 228]
QA_RADSAT_EXCLUSION_VALUES = [1]
ACCEPTED_DEVIATION_IN_DEGREES = 5

SURFACE_REFLECTANCE_BANDS = [f"SR_B{band_id}" for band_id in range(1,8)]
SURFACE_TEMPERATURE_BANDS = ["ST_B10", "ST_ATRAN", "ST_DRAD", "ST_TRAD", "ST_URAD", "ST_EMIS", "ST_EMSD"]
INDEX_BANDS = ["NDVI", "NDWI", "NDBI"]

ALL_BANDS = SURFACE_REFLECTANCE_BANDS + SURFACE_TEMPERATURE_BANDS + INDEX_BANDS


def mask_specified_values(qa_matrix,qa_exclusion_values,band_matrix, nodata_value):
    """
    Function that masks band matrix based on the QA matrix.
    :param qa_matrix: Matrix containing pixel level QA values
    :param qa_exclusion_values: Array of QA values to be masked
    :param band_matrix: Matrix containing band values
    :param nodata_value: Value representing NULL/NaN in the band matrix
    :return:
    """
    mask = np.isin(qa_matrix, qa_exclusion_values)
    masked_band_matrix = np.where(mask, nodata_value, band_matrix)
    return masked_band_matrix

def mask_surface_temperature(qa_st_matrix, band_matrix, nodata_value, accepted_deviation):
    """
    Function that masks band matrix where surface temperature uncertainty is greater than the accepted deviation.
    :param qa_st_matrix: Matrix containing pixel level QA surface temperature uncertainty values
    :param band_matrix: Matrix containing band values
    :param nodata_value: Value representing NULL/NaN in the band matrix
    :param accepted_deviation: Threshold of the accepted surface temperature uncertainty in Celsius
    :return:
    """
    accepted_deviation_kelvins = accepted_deviation + 273.15
    mask = qa_st_matrix > accepted_deviation_kelvins
    masked_band_matrix = np.where(mask, nodata_value, band_matrix)
    return masked_band_matrix

def create_masked_bands_for_tile(tile_identifier, input_base_directory_path, output_base_directory_path, qa_pixel_matrix,
                                                qa_radsat_matrix, qa_aerosol_matrix, qa_st_matrix):
    """
    Function that creates masked Landsat raster files given the QA matrices for a given tile for all bands.
    :param tile_identifier: Name of the tile
    :param input_base_directory_path: Path of the directory where all the directories of bands to be masked are stored
    :param output_base_directory_path: Path of the directory where all the directories of masked bands will be stored
    :param qa_pixel_matrix: Matrix containing band pixel quality assessment values
    :param qa_radsat_matrix: Matrix containing information which pixels are saturated and are unusable
    :param qa_aerosol_matrix: Matrix containing information about pixel aerosol coverage
    :param qa_st_matrix: Matrix containing uncertainty of the surface temperature band in Kelvin
    :return: Tuple containing the number of all pixels in the rasters and the number of pixels that have been masked
            in the rasters
    """

    all_pixels = 0
    masked_pixels = 0

    # Iterate over all bands
    for band_id in ALL_BANDS:
        band_file_name = os.path.join(input_base_directory_path, f"T1_{band_id}", f"{tile_identifier}_T1_{band_id}.TIF")


        with rasterio.open(band_file_name) as band_file:
            band_profile = band_file.profile
            band_matrix_original = band_file.read()
            data_type = band_matrix_original.dtype
            nodata_value = np.array([band_file.nodata]).astype(data_type)[0]

            band_matrix = mask_specified_values(qa_pixel_matrix,QA_PIXEL_EXCLUSION_VALUES,band_matrix_original, nodata_value)
            band_matrix = mask_specified_values(qa_radsat_matrix,QA_RADSAT_EXCLUSION_VALUES,band_matrix, nodata_value)

            # Only perform aerosol masking for surface reflectance bands
            if band_id in SURFACE_REFLECTANCE_BANDS + INDEX_BANDS:
                band_matrix = mask_specified_values(qa_aerosol_matrix,QA_AEROSOL_EXCLUSION_VALUES,band_matrix, nodata_value)

            # Only perform surface temperature masking for the band containing surface temperature data
            if band_id == "ST_B10":

                band_matrix = mask_surface_temperature(qa_st_matrix, band_matrix, nodata_value, ACCEPTED_DEVIATION_IN_DEGREES)



            output_file_name = os.path.join(output_base_directory_path, f"T1_{band_id}",
                                            f"{tile_identifier}_T1_{band_id}.TIF")
            
            # Ensure the directory exists
            os.makedirs(os.path.dirname(output_file_name), exist_ok=True)

            with rasterio.open(output_file_name, "w", **band_profile) as output_file:
                output_file.write(band_matrix)

        all_pixels+= np.count_nonzero(band_matrix_original != nodata_value)
        masked_pixels+=  (np.count_nonzero(band_matrix == nodata_value) -
                          np.count_nonzero(band_matrix_original == nodata_value))


    return all_pixels, masked_pixels



def create_masked_bands(input_base_directory_path, output_base_directory_path):
    """
    Function that creates masked Landsat raster files based on the respective QA rasters of all tiles and bands within
    a directory.
    :param input_base_directory_path: Path to the directory containing directories of all bands to be masked
    :param output_base_directory_path: Path to the directory containing directories of all bands where the masked
    rasters will be saved
    :return: Ratio of the masked pixels against all pixels in the rasters
    """

    qa_pixel_directory = "T1_QA_PIXEL"
    qa_radsat_directory = "T1_QA_RADSAT"
    qa_aerosol_directory = "T1_SR_QA_AEROSOL"
    qa_st_directory = "T1_ST_QA"

    # Get all tile file identifiers
    b1_tile_identifiers = os.listdir(os.path.join(input_base_directory_path, "T1_SR_B1"))
    tile_identifiers = ["_".join(b1_tile_identifier.split("_")[:6]) for b1_tile_identifier in b1_tile_identifiers]

    total_pixel_count = 0
    total_masked_pixel_count = 0

    # Iterate over tile identifiers
    for tile_identifier in tqdm(tile_identifiers):
        try:
            # Skip if either file path contains '_T2_'
            if '.gitkeep' in tile_identifier:
                continue

            # For each tile identifier load the QA matrices
            with rasterio.open(os.path.join(input_base_directory_path, qa_pixel_directory,
                                            f"{tile_identifier}_{qa_pixel_directory}.TIF")) as qa_pixel_file:
                qa_pixel_matrix = qa_pixel_file.read()

            with rasterio.open(os.path.join(input_base_directory_path, qa_radsat_directory,
                                            f"{tile_identifier}_{qa_radsat_directory}.TIF")) as qa_radsat_file:
                qa_radsat_matrix = qa_radsat_file.read()

            with rasterio.open(os.path.join(input_base_directory_path, qa_aerosol_directory,
                                            f"{tile_identifier}_{qa_aerosol_directory}.TIF")) as qa_aerosol_file:
                qa_aerosol_matrix = qa_aerosol_file.read()

            with rasterio.open(os.path.join(input_base_directory_path, qa_st_directory,
                                            f"{tile_identifier}_{qa_st_directory}.TIF")) as qa_st_file:
                qa_st_matrix = qa_st_file.read()

            # Create the masked rasters for the tile identifier
            pixel_count, masked_pixel_count = create_masked_bands_for_tile(
                tile_identifier, 
                input_base_directory_path, 
                output_base_directory_path,
                qa_pixel_matrix, 
                qa_radsat_matrix, 
                qa_aerosol_matrix,
                qa_st_matrix
            )

            total_pixel_count += pixel_count
            total_masked_pixel_count += masked_pixel_count

        except rasterio.errors.RasterioIOError:
            print(f"File not found for tile_identifier: {tile_identifier}, skipping.")
            continue


    return total_masked_pixel_count/total_pixel_count