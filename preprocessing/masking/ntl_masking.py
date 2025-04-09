import os
import rasterio
import numpy as np
from preprocessing.masking.landsat_masking import mask_specified_values
from tqdm import tqdm

QA_EXCLUSION_VALUES = [1, 2, 4, 8, 16, 256, 512, 1024, 2048]
CLOUD_EXCLUSION_VALUES = [0b10, 0b11]

def mask_values_based_on_6_7_bit(qa_matrix, exclusion_values, band_matrix, nodata_value):
    """
    Mask values based on specific bits in the QA matrix.

    Args:
        qa_matrix (np.ndarray): The quality assurance matrix.
        exclusion_values (list): List of values to be excluded.
        band_matrix (np.ndarray): The band data matrix.
        nodata_value (int or float): The value used for nodata.

    Returns:
        np.ndarray: The masked band matrix.
    """
    qa_matrix = qa_matrix.astype(np.int64)
    shifted_qa_matrix = qa_matrix >> 5
    mask = np.isin(shifted_qa_matrix & 0b11, exclusion_values)
    masked_band_matrix = np.where(mask, nodata_value, band_matrix)

    return masked_band_matrix

def mask_day_night_band(input_file_directory, output_file_directory):
    """
    Mask the day/night band using specified exclusion values and save the output.

    Args:
        input_file_directory (str): Directory containing input files.
        output_file_directory (str): Directory to save output files.

    Returns:
        float: The ratio of masked pixels to total pixels.
    """
    ntl_file_list = os.listdir(input_file_directory)
    all_pixels = 0
    masked_pixels = 0

    for ntl_file in tqdm(ntl_file_list):
        if ntl_file == '.gitkeep':
            continue

        path_to_file = os.path.join(input_file_directory, ntl_file)

        with rasterio.open(path_to_file) as dnb_file:
            cloud_matrix = dnb_file.read(1)
            band_matrix_original = dnb_file.read(2)
            qa_matrix = dnb_file.read(3)

            band_profile = dnb_file.profile
            nodata_value = -9999

            band_matrix = mask_specified_values(
                qa_matrix,
                QA_EXCLUSION_VALUES,
                band_matrix_original,
                nodata_value
            )

            band_matrix = mask_values_based_on_6_7_bit(
                cloud_matrix,
                CLOUD_EXCLUSION_VALUES,
                band_matrix,
                nodata_value
            )

            output_file_name = os.path.join(output_file_directory, ntl_file)
            band_profile.update(count=1, nodata=nodata_value)

            with rasterio.open(output_file_name, "w", **band_profile) as output_file:
                output_file.write(band_matrix, 1)

        all_pixels += np.count_nonzero(band_matrix_original != nodata_value)
        masked_pixels += np.count_nonzero(
            (band_matrix == nodata_value) & (band_matrix_original != nodata_value)
        )

    return masked_pixels / all_pixels
