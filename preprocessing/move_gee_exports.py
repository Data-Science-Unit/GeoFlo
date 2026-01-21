import os
import shutil
import yaml


def move_files_by_level(src_path, keyword, dest_base_path, year, admin_levels):
    """
    Moves files containing a keyword into admin-level subfolders by year.

    Parameters:
    - src_path: folder where the files are currently stored
    - keyword: string to filter files (e.g., 'landsat', 'landcover')
    - dest_base_path: base destination folder
    - year: year folder under destination
    - admin_levels: list of admin levels (e.g., [2, 3])
    """
    # Filter files by keyword
    files = [f for f in os.listdir(src_path) if keyword.lower() in f.lower()]

    # Organize files by admin level
    files_by_level = {}
    for lvl in admin_levels:
        key = f"adm{lvl}"
        files_by_level[key] = [f for f in files if key in f.lower()]

    # Destination folder for this keyword
    dest_path = os.path.join(dest_base_path, keyword.lower(), str(year))
    os.makedirs(dest_path, exist_ok=True)

    # Move files into their respective admin folders
    for lvl, files in files_by_level.items():
        adm_folder = os.path.join(dest_path, lvl)
        os.makedirs(adm_folder, exist_ok=True)

        for f in files:
            src_file = os.path.join(src_path, f)
            dst_file = os.path.join(adm_folder, f)
            shutil.move(src_file, dst_file)
            print(f"Moved {f} -> {adm_folder}")


def oragnise_gee_export_files(config_file_path):

    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)

    year = config['pre_processing_info']['year']
    admin_levels = config['pre_processing_info']['admin_levels']
    gee_file_path = config['pre_processing_info']['gee_downloads_dir']
    destination_base_path = config['pre_processing_info']['base_downloads_dir']

    move_files_by_level(gee_file_path, "LandsatStats", destination_base_path, year, admin_levels)
    move_files_by_level(gee_file_path, "LandCoverRatios", destination_base_path, year, admin_levels)
    move_files_by_level(gee_file_path, "AnnualNTL_Stats", destination_base_path, year, admin_levels)
    move_files_by_level(gee_file_path, "VidaBuildings", destination_base_path, year, admin_levels)
