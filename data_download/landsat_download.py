import os
import argparse
import requests as rq
import geopandas as gpd
import yaml
import warnings
from tqdm import tqdm
from bs4 import BeautifulSoup
import rasterio

warnings.filterwarnings("ignore")

landsat_band_dictionary = {
    "landsat-c2l2-sr": [
        'coastal', 'blue', 'green', 'red', 'nir08', 'swir16', 'swir22',
        'qa_aerosol', 'qa_pixel', 'qa_radsat'
    ],
    "landsat-c2l2-st": [
        'lwir11', 'TRAD', 'URAD', 'DRAD', 'ATRAN', 'EMIS', 'EMSD', 'CDIST', 'qa'
    ]
}

def fetch_stac_server(query):
    search_url = "https://landsatlook.usgs.gov/stac-server/search"
    query_return = rq.post(search_url, json=query).json()
    
    error = query_return.get("message", "")
    if error:
        raise Exception(f"STAC-Server failed and returned: {error}")

    print(f"{len(query_return['features'])} STAC items found")
    return query_return['features']

def select_best_scenes(query_return, max_scenes=100):
    sorted_scenes = sorted(query_return, key=lambda x: x['properties']['eo:cloud_cover'])
    
    selected_scenes = []
    covered_paths_rows = set()

    for scene in sorted_scenes:
        wrs_path = scene['properties']['landsat:wrs_path']
        wrs_row = scene['properties']['landsat:wrs_row']
        path_row = (wrs_path, wrs_row)

        if path_row not in covered_paths_rows:
            selected_scenes.append(scene)
            covered_paths_rows.add(path_row)

        if len(selected_scenes) >= max_scenes:
            break
    
    print(f"Selected {len(selected_scenes)} best scenes.")
    return selected_scenes

def download_file_with_auth(url, base_dir, session):
    filename = os.path.basename(url)
    parts = filename.split('_')
    if 'SR_QA_AEROSOL' in filename:
        folder_name = 'T1_' + '_'.join(parts[-3:]).replace('.TIF', '')
    else:
        folder_name = 'T1_' + '_'.join(parts[-2:]).replace('.TIF', '')
    
    dir_path = os.path.join(base_dir, folder_name)
    os.makedirs(dir_path, exist_ok=True)
    
    file_path = os.path.join(dir_path, filename)
    
    # if os.path.exists(file_path):
    #     print(f"File {filename} already exists in {dir_path}. Skipping download.")
    #     return

    response = session.get(url, stream=True)
    
    if response.status_code == 200:
        if 'image/tiff' not in response.headers.get('Content-Type', ''):
            print(f"Warning: {filename} might not be a valid TIFF file.")
        
        with open(file_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=1024):
                if chunk:
                    f.write(chunk)
        print(f"Downloaded {filename}")
    else:
        print(f"Failed to download {filename}. Status code: {response.status_code}")

def download_scenes(query_params, bands, output_path, session):
    query_return = fetch_stac_server(query_params)
    best_scenes = select_best_scenes(query_return)

    os.makedirs(output_path, exist_ok=True)
    
    for scene in tqdm(best_scenes, desc="Processing Scenes"):
        for band in bands:
            band_link = scene['assets'][band]['href']
            download_file_with_auth(band_link, output_path, session)

def login_to_usgs(username, password):
    login_url = 'https://ers.cr.usgs.gov/login'

    session = rq.Session()
    r = session.get(login_url)
    soup = BeautifulSoup(r.content, 'html.parser')
    csrf_token = soup.find('input', attrs={'name': 'csrf'})['value']

    login_data = {
        "username": username,
        "password": password,
        "csrf": csrf_token
    }
    login_response = session.post(login_url, data=login_data)

    if login_response.ok:
        print("Logged in successfully.")
        return session
    else:
        raise Exception("Login failed.")

def download_landsat_data(config_file):
    with open(config_file, 'r') as file:
        config = yaml.safe_load(file)
    
    output_path = config['landsat_download']['output_path']
    shp_path = config['boundary_information']['boundary_path']
    aoi_gdf = gpd.read_file(shp_path)
    
    query_params = config['landsat_download']['query_params']
    query_params['bbox'] = tuple(aoi_gdf.total_bounds)

    usgs_username = config['landsat_download']['usgs_credentials']['username']
    usgs_password = config['landsat_download']['usgs_credentials']['password']

    session = login_to_usgs(usgs_username, usgs_password)

    for collection in ['landsat-c2l2-sr', 'landsat-c2l2-st']:
        print(f"Processing scenes from collection {collection}...")
        query_params["collections"] = [collection]
        band_list = landsat_band_dictionary[collection]
        download_scenes(query_params, band_list, output_path, session)


def check_landsat_files(downloaded_tiffs_dir):
    
    tif_file_paths = [
        os.path.join(downloaded_tiffs_dir, file)
        for file in os.listdir(downloaded_tiffs_dir)
        if file.lower().endswith('.tif')
        ]

    bad_files = []
    for tif_path in tif_file_paths:
        try:
            with rasterio.open(tif_path) as src:
                continue
        except rasterio.errors.RasterioIOError:
            print(f"{tif_path} is not a valid TIFF file. Adding file to bad files list.")
            bad_files.append(tif_path)
        
    return bad_files

if __name__ == '__main__':
    # Set up argument parser for managing command-line inputs
    parser = argparse.ArgumentParser(description="Process configuration file")
    parser.add_argument('config_file', type=str,
                        help='Path to the configuration YAML file')
    
    # Parse the command-line arguments
    args = parser.parse_args()

    download_landsat_data(args.config_file)    
    # TODO need to add check_landsat_files function to end of logic