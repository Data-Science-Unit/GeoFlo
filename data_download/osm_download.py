import requests
from bs4 import BeautifulSoup
import zipfile
import os
import yaml

def download_shapefile(country: str, year: str) -> str:
    """
    Downloads a shapefile for a given country and year from GeoFabrik.

    Args:
        country (str): The name of the country.
        year (str): The year in 'YYYY' format.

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
    if filename in zip_files:
        download_url = url + filename
        with requests.get(download_url, stream=True) as r:
            r.raise_for_status()
            #TODO change filename to include appropriate path
            with open(filename, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        print(f"Downloaded {filename}")
        return filename
    else:
        raise FileNotFoundError(f"{filename} not found.")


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
    
    country = config["osm_download"]["country"]
    year = config["osm_download"]["year"]
    output_path = config["osm_download"]["output_path"]

    output_path = os.path.join(output_path, country, str(year))

    download_osm_for_country(country, str(year), output_path)



if __name__ == "__main__":
    # sample inputs
    country = "mozambique"
    year = "2023"
    output_dir = "desired_output_directory"
    
    download_osm_data(country, year, output_dir)