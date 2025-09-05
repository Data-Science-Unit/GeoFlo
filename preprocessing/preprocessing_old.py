import os
import time
import shutil
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from tqdm import tqdm

# from preprocessing.masking.ntl_masking import mask_day_night_band
from preprocessing.masking.landsat_masking import create_masked_bands


def change_crs(input_file_path, output_file_path, new_crs):
    """
    Function that converts the CRS of a raster file (e.g. TIF file) and saves it to a new file

    :param input_file_path: Path of the file to be converted
    :param output_file_path: Path of the file where the converted file is to be saved
    :param new_crs: Name of the CRS
    """
    # Open the original raster file
    # TODO add check to see if CRS needs to be changed!!!
    with rasterio.open(input_file_path) as input_file:
        original_crs = input_file.crs
        transform, width, height = calculate_default_transform(original_crs, new_crs, input_file.width,
                                                               input_file.height, *input_file.bounds)
        # Change the metadata of the file
        metadata = input_file.meta.copy()
        metadata.update({
            'crs': new_crs,
            'transform': transform,
            'width': width,
            'height': height,
            'compress': input_file.compression
        })

        # Save the new file
        with rasterio.open(output_file_path, 'w', **metadata) as output_file:
            reproject(
                source=rasterio.band(input_file, 1),
                destination=rasterio.band(output_file, 1),
                src_transform=input_file.transform,
                src_crs=input_file.crs,
                dst_transform=transform,
                dst_crs=new_crs,
                resampling=Resampling.nearest)


def convert_TIF_directory_CRS(input_directory_path, output_directory_path, new_crs, delete_original):
    """
    Function that converts the CRS of all the raster files within a directory and saves them to a new directory
    :param input_directory_path: Path of the directory where the to be converted files are located
    :param new_crs: Name of the CRS to which to convert the files
    :param delete_original: True/False to delete directory with original data 
    """
    file_names = os.listdir(input_directory_path)
    file_list = [file for file in file_names if file.lower().endswith('.tif')]

    
    # Iterate over all the files in the directory and convert their CRS
    for file_name in tqdm(file_list):
        input_file_path = os.path.join(input_directory_path, file_name)
        output_file_path = os.path.join(output_directory_path, file_name)
        change_crs(input_file_path, output_file_path, new_crs)
    
    if delete_original:
        shutil.rmtree(input_directory_path)


def set_nodata_value_for_dir(input_directory, output_directory, nodata_value):
    """
    Set the nodata value for all TIFF files in a directory and save them to an output directory.

    Parameters:
    input_directory (str): Directory containing the input TIFF files.
    output_directory (str): Directory where the output files with updated nodata values will be saved.
    nodata_value (int or float): The nodata value to set for each file.
    
    """
    # List all TIFF files in the input directory
    input_files = [
        f for f in os.listdir(input_directory) 
        if f.lower().endswith('.tif')
    ]

    for file in tqdm(input_files, desc="Processing files"):
        input_path = os.path.join(input_directory, file)

        # Open the input file and update its profile
        with rasterio.open(input_path) as src:
            profile = src.profile
            data = src.read()
        
        profile.update(nodata=nodata_value)
        
        # Write the updated file to the output directory
        output_file = os.path.join(output_directory, file)
        
        with rasterio.open(output_file, 'w', **profile) as dst:
            dst.write(data)
            dst.nodata = nodata_value


# TODO not being used!! Determine if still needed
def check_nodata_value(raster_fpath, nodata_value):
    """
    Check if the 'nodata' value of a raster file matches the desired value.

    Parameters:
    raster_fpath (str): The file path to the raster file.
    nodata_value (int or float): The desired 'nodata' value to check against.

    Returns:
    bool: True if the current 'nodata' value matches the desired value, False otherwise.
    """
    with rasterio.open(raster_fpath) as src:
        current_nodata = src.nodata
        return current_nodata == nodata_value


def create_band_index_raster(first_band_file_path, second_band_file_path, output_file_path):
    """
    Function that creates a new raster file by calculating band index as such:
    (first_band - second_band) / (first_band + second_band).
    :param first_band_file_path: Path to the raster file of the first input band file
    :param second_band_file_path: Path to the raster file of the second input band file
    :param output_file_path: Path to save the calculated band index file
    """
    # Skip if either file path contains '_T2_'
    if '_T2_' in first_band_file_path or '_T2_' in second_band_file_path:
        print("Skipping files due to '_T2_' in path.")
        return

    try:
        with rasterio.open(first_band_file_path) as first_band_file:
            first_band_matrix = first_band_file.read(masked=True)
            profile = first_band_file.profile

        with rasterio.open(second_band_file_path) as second_band_file:
            second_band_matrix = second_band_file.read(masked=True)

        index_matrix = (first_band_matrix - second_band_matrix) / (first_band_matrix + second_band_matrix)

        with rasterio.open(output_file_path, "w", **profile) as output_file:
            output_file.write(index_matrix)

    except rasterio.errors.RasterioIOError as e:
        print(f"Error opening file: {e}")


def create_all_tile_band_index_rasters(first_band_name, second_band_name, index_name, base_band_directory):
    """
    Function that creates index raster file of all tiles in the first band directory, based on the formula:
    (first_band - second_band) / (first_band + second_band).
    :param first_band_name: Name of the first band directory
    :param second_band_name: Name of the second band directory
    :param index_name: Name of the index directory (must exist)
    :param base_band_directory:  Path of the directory where all the band directories are located
    """

    for file_name in tqdm(os.listdir(os.path.join(base_band_directory, first_band_name))):

        if file_name == '.gitkeep':
            continue

        first_band_path = os.path.join(base_band_directory, first_band_name, file_name)

        file_identifier = "_".join(file_name.split("_")[:-3])
        second_band_path = os.path.join(base_band_directory, second_band_name,
                                        f"{file_identifier}_{second_band_name}.TIF")

        output_file_path = os.path.join(base_band_directory, index_name, f"{file_identifier}_{index_name}.TIF")
        directory_path = os.path.dirname(output_file_path)

        os.makedirs(directory_path, exist_ok=True)

        create_band_index_raster(first_band_path, second_band_path, output_file_path)


def preprocess_land_cover_data(base_downloads_dir, year, new_crs, delete_original=False):
    """
    Preprocess land cover data by checking and adjusting nodata values and 
    coordinate reference systems (CRS) of raster files.

    Parameters:
    base_downloads_dir (str): Base directory where land cover data is stored.
    year (int): Year of the land cover data to process.
    new_crs: The desired CRS to which files should be converted.
    delete_original (bool, optional): Whether to delete original files after processing. Defaults to False.

    """
    # Define directories for input, temporary processing, and output
    land_cover_input_dir = os.path.join(base_downloads_dir, f'esri_land_class/{year}/utm')
    land_cover_temp_dir = os.path.join(base_downloads_dir, f'esri_land_class/{year}/fixed_files')
    os.makedirs(land_cover_temp_dir, exist_ok=True)
    land_cover_output_dir = os.path.join(os.path.dirname(land_cover_input_dir), "preprocessed")
    os.makedirs(land_cover_output_dir, exist_ok=True)

    # Set nodata values for files in the input directory
    set_nodata_value_for_dir(land_cover_input_dir, land_cover_temp_dir, 0)

    # Get list of files in the temporary directory
    input_files = [
        f for f in os.listdir(land_cover_temp_dir) 
        if f.lower().endswith('.tif')
    ]

    # Check the CRS of the first file
    first_file_path = os.path.join(land_cover_temp_dir, input_files[0])
    with rasterio.open(first_file_path) as src:
        current_crs = src.crs

    if current_crs == new_crs:
        print(f"CRS is already correct for ESRI land class data.")
        print("Moving files to output directory.")
        for file_name in input_files:
            # Recreate the file path and move outside the with block
            src_path = os.path.join(land_cover_temp_dir, file_name)
            dst_path = os.path.join(land_cover_output_dir, file_name)
            # potential locking issue, hence sleep
            time.sleep(1)
            print(f"Moving {src_path} to {dst_path}")
            shutil.move(src_path, dst_path) 
        print("All files moved to temp directory") 
    
    else:    
        # Convert CRS if files are not already in the correct CRS
        convert_TIF_directory_CRS(
            land_cover_temp_dir, 
            land_cover_output_dir, 
            new_crs, 
            delete_original
        )
    

def preprocess_landsat_data(base_downloads_dir, year, new_crs, delete_original=False):
    """
    Preprocess Landsat data by converting CRS, creating index rasters, and masking tiles.

    Parameters:
    base_downloads_dir (str): Base directory where Landsat data is stored.
    year (int): Year of the Landsat data to process.
    new_crs: The desired CRS to which files should be converted.
    delete_original (bool, optional): Whether to delete original files after processing. Defaults to False.
    
    """
    # Step 1 - Convert to correct CRS
    print("Step 1 - Converting CRS of the Landsat band images...")
    landsat_input_dir = os.path.join(base_downloads_dir, f'landsat/{year}/utm')
    landsat_output_dir = os.path.join(os.path.dirname(landsat_input_dir), "preprocessed")
    os.makedirs(landsat_output_dir, exist_ok=True)

    landsat_band_directories = [directory for directory in os.listdir(landsat_input_dir)
                                if os.path.isdir(os.path.join(landsat_input_dir, directory))]
    
    for directory in tqdm(landsat_band_directories, desc="Processing directories"):
        print(f"Processing Landsat directory: {directory}")
        input_directory = os.path.join(landsat_input_dir, directory)
        output_directory = os.path.join(landsat_output_dir, directory)
        os.makedirs(output_directory, exist_ok=True)

        # Get list of TIFF files in the input directory
        input_files = [f for f in os.listdir(input_directory) if f.lower().endswith('.tif')]

        if input_files:
            # Check the CRS of the first file
            first_file_path = os.path.join(input_directory, input_files[0])
            with rasterio.open(first_file_path) as src:
                current_crs = src.crs
                if current_crs == new_crs:
                    print(f"CRS is already correct for {directory}. Moving files to output directory.")
                    for file_name in input_files:
                        src_path = os.path.join(input_directory, file_name)
                        dst_path = os.path.join(output_directory, file_name)
                        shutil.move(src_path, dst_path)
                    continue

        # If CRS is not correct, convert it
        convert_TIF_directory_CRS(input_directory, output_directory, new_crs, delete_original)
    
    # Step 2 - Create index rasters from Landsat data
    print("Step 2 - Creating index rasters from Landsat data...")
    create_all_tile_band_index_rasters("T1_SR_B5", "T1_SR_B4", "T1_NDVI", landsat_output_dir)
    create_all_tile_band_index_rasters("T1_SR_B3", "T1_SR_B5", "T1_NDWI", landsat_output_dir)
    create_all_tile_band_index_rasters("T1_SR_B6", "T1_SR_B5", "T1_NDBI", landsat_output_dir)
    
    # Step 3 - Mask the Landsat raster tiles based on their QA rasters
    print("Step 3 - Masking Landsat raster tiles...")
    landsat_masked_output_dir = os.path.join(os.path.dirname(landsat_input_dir), "masked")
    os.makedirs(landsat_masked_output_dir, exist_ok=True)

    landsat_masked_pixel_ratio = create_masked_bands(landsat_output_dir, landsat_masked_output_dir)
    print(f"Out of all Landsat pixels {landsat_masked_pixel_ratio} of them have been masked.")
    print("Removing old Landsat data...")
    shutil.rmtree(landsat_output_dir)
    print("Landsat data preprocessing complete!")
    

def preprocess_ntl_data(base_downloads_dir, year, new_crs, delete_original=False):
    ntl_input_dir = os.path.join(base_downloads_dir, f'ntl/{year}/utm')
    ntl_temp_dir = os.path.join(base_downloads_dir, f'ntl/{year}/fixed_files')
    os.makedirs(ntl_temp_dir, exist_ok=True)
    ntl_output_dir = os.path.join(os.path.dirname(ntl_input_dir), "preprocessed")
    os.makedirs(ntl_output_dir, exist_ok=True)

    # Set nodata values for files in the input directory
    set_nodata_value_for_dir(ntl_input_dir, ntl_temp_dir, -9999)

    if delete_original:
        shutil.rmtree(ntl_input_dir)
    
    # Get list of files in the temporary directory
    input_files = [
        f for f in os.listdir(ntl_temp_dir) 
        if f.lower().endswith('.tif')
    ]

    # Check the CRS of the first file
    first_file_path = os.path.join(ntl_temp_dir, input_files[0])
    with rasterio.open(first_file_path) as src:
        current_crs = src.crs

    if current_crs == new_crs:
        print(f"CRS is already correct for NOAA VIIRS ntl data.")
        print("Moving files to output directory.")
        for file_name in input_files:
            # Recreate the file path and move outside the with block
            src_path = os.path.join(ntl_temp_dir, file_name)
            dst_path = os.path.join(ntl_output_dir, file_name)
            # potential locking issue, hence sleep
            time.sleep(1)
            print(f"Moving {src_path} to {dst_path}")
            shutil.move(src_path, dst_path) 
        print("All files moved to preprocessed directory") 

    else:    
        # Convert CRS if files are not already in the correct CRS
        convert_TIF_directory_CRS(
            ntl_temp_dir, 
            ntl_output_dir, 
            new_crs, 
            delete_original
        )


def preprocess_geographic_data(config):
    """
    Main function to preprocess geographic data including land cover, Landsat, and nighttime light data.
    
    Parameters:
    config (dict): Configuration dictionary containing preprocessing parameters and directory paths.
    """
    print("-------------------STARTING PROCESSING-------------------------")
    new_crs = config['pre_processing_info']['crs']
    base_downloads_dir = config['pre_processing_info']['base_downloads_dir']
    delete_original_data = config['pre_processing_info']['delete_original_data']

    print("-------------------ESRI DATA PROCESSING-------------------------")
    print("Starting CRS conversion for ESRI LAND COVER to EPSG:4326")
    land_cover_year = config['land_cover_download']['year']
    preprocess_land_cover_data(base_downloads_dir, land_cover_year, new_crs, delete_original_data)

    # print("-------------------LANDSAT DATA PROCESSING-------------------------")
    # print("Starting preprocessing of Landsat data...")
    # landsat_date_range = config['landsat_download']['query_params']['daterange']
    # landsat_start_date = landsat_date_range.split('/')[0]
    # landsat_year = landsat_start_date.split('-')[0]
    # preprocess_landsat_data(base_downloads_dir, landsat_year, new_crs, delete_original_data)
    
    print("-------------------NTL DATA PROCESSING-------------------------")
    print("Starting preprocessing of NTL data...")
    ntl_year = config['night_time_light_download']['year']
    preprocess_ntl_data(base_downloads_dir, ntl_year, new_crs, delete_original_data)

    print("-------------------PROCESSING COMPLETE-------------------------")
