import requests
from bs4 import BeautifulSoup
import zipfile
import os
import yaml
import time

def download_shapefile(country: str, year: str, max_retries: int = 5) -> str:
    """
    Downloads a shapefile for a given country and year from GeoFabrik with retry logic.

    Args:
        country (str): The name of the country.
        year (str): The year in 'YYYY' format.
        max_retries (int): Maximum number of retry attempts.

    Returns:
        str: The filename of the downloaded shapefile.

    Raises:
        FileNotFoundError: If the file is not found on the server.
    """
    # URL of the GeoFabrik Africa directory
    url = "https://download.geofabrik.de/africa/"
    
    # Construct the expected filename with shortened year
    short_year = year[2:]  # Extract last two digits of the year
    filename = f"{country}-{short_year}0101-free.shp.zip"
    
    # Fetch the page content
    response = requests.get(url)
    soup = BeautifulSoup(response.content, 'html.parser')
    
    # Find all links ending with .zip
    zip_files = [a['href'] for a in soup.find_all('a', href=True) if a['href'].endswith('.zip')]
    
    # Download the specified file if it exists
    if filename not in zip_files:
        download_url = url + filename
        raise FileNotFoundError(f"{filename} not found at {download_url}")
    
    download_url = url + filename
    
    # Download with retry logic
    for attempt in range(max_retries):
        try:
            # Check if file exists and get its size for resume
            resume_header = {}
            if os.path.exists(filename):
                existing_size = os.path.getsize(filename)
                resume_header = {'Range': f'bytes={existing_size}-'}
                print(f"Resuming download from byte {existing_size}")
            
            # Make the request with timeout and resume support
            with requests.get(download_url, stream=True, headers=resume_header, 
                            timeout=(10, 30)) as r:  # (connection timeout, read timeout)
                r.raise_for_status()
                
                # Check if server supports resume
                mode = 'ab' if r.status_code == 206 else 'wb'
                
                # Get total file size for progress tracking
                total_size = int(r.headers.get('content-length', 0))
                
                with open(filename, mode) as f:
                    downloaded = existing_size if mode == 'ab' else 0
                    for chunk in r.iter_content(chunk_size=1024*1024):  # 1MB chunks
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            # Progress indicator
                            if total_size > 0:
                                progress = (downloaded / (total_size + (existing_size if mode == 'ab' else 0))) * 100
                                print(f"\rProgress: {progress:.1f}%", end='', flush=True)
                
                print(f"\nDownloaded {filename}")
                return filename
                
        except (requests.exceptions.ChunkedEncodingError, 
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout) as e:
            print(f"\nAttempt {attempt + 1}/{max_retries} failed: {e}")
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff: 1, 2, 4, 8, 16 seconds
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"Failed to download after {max_retries} attempts")
                raise


def unzip_file(file_path: str, output_dir: str) -> None:
    """
    Unzips the specified file into a given directory.

    Args:
        file_path (str): The path to the zip file.
        output_dir (str): The directory to extract files into.
    """
    # Ensure the output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Unzip the file
    with zipfile.ZipFile(file_path, 'r') as zip_ref:
        zip_ref.extractall(output_dir)
    
    print(f"Extracted {file_path} to {output_dir}")


def download_osm_for_country(country, year, output_dir):
    """
    The main function to download and unzip the shapefile.
    """
    try:
        print(f"Beginning OSM download for {country}")
        # Download the file
        filename = download_shapefile(country, year)
        
        # Unzip the file
        unzip_file(filename, output_dir)
        
    except FileNotFoundError as e:
        print(e)


def download_osm_data(config_file_path):

    with open(config_file_path, 'r') as file:
        config = yaml.safe_load(file)
    
    country = config["country"]
    year = config["year"]
    output_path = config["osm_download"]["output_path"]

    output_path = os.path.join(output_path, str(year))

    download_osm_for_country(country, str(year), output_path)



if __name__ == "__main__":
    # sample inputs
    country = "mozambique"
    year = "2023"
    output_dir = "desired_output_directory"
    
    download_osm_for_country(country, year, output_dir)