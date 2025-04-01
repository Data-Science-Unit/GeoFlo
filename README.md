# GeoFlo
<div align="center">
  <img src="images\GeoFlo_pipeline.PNG" alt="Alt text">
  <p>Figure 1: Illustration of the GeoFlo pipeline processes.</p>
</div>

*An automated data pipeline for downloading, preprocessing, and feature extraction of geospatial datasets, designed to support comprehensive environmental and demographic analysis.*

## 📦 Requirements

### Environment & Libraries 
To run this data pipeline, you need to have Conda installed. Conda is a package manager that simplifies the installation of packages and their dependencies. 

You will also need to install the `geospatial` library, which provides tools for handling and processing geospatial data. This can be installed by using `conda` or `mamba`. (You may also use `miniconda` as a lighter method to `conda`.) 

To set up your environment, use the following commands:

```bash
conda create --name myenv
conda activate myenv
conda install -c conda-forge geospatial
```

Using mamba:
```bash
mamba install -c conda-forge geospatial
```

### Credentials
<!-- TODO: enter small description of these two sections -->

#### Google Earth Engine Registration 
To use GeoFlo for downloading data, you need to have an active Google Earth Engine (GEE) account. This account is essential for accessing and exporting geospatial datasets from Earth Engine's extensive catalog. 

If you don't already have an account, you can sign up at the [Google Earth Engine website](https://earthengine.google.com/). Once your account is set up, ensure that you have the necessary permissions for exporting data to Google Drive and accessing the specified datasets. 
In order to use Google Earth Engine (GEE), you will need to register for a cloud project, which can be done [here]("https://code.earthengine.google.com/register"). 

*Note: Earth Engine, Google's geospatial science platform in Google Cloud, is available for paid commercial use and remains free for academic and research use.*

You will also need to configure your Earth Engine project and drive folder in the configuration file accordingly. Populate the `earth_engine_info` parameter in the `download_config.yml` file:
```yml
earth_engine_info : 
  project_name : "your_project_name_here"
  drive_folder : "earthengine"
```

#### USGS Registration 
As well as a GEE account, you will also need a USGS account, to download LandSat data. You can register [here]("https://ers.cr.usgs.gov/register").

You will need your username and password to populate the `usgs_credentials` in the config file:
```yml
landsat_download : 
  download : True
  usgs_credentials:
    username : 'your_username_here'
    password : 'your_password_here'
```

### National & Subnational Administrative Boundaries
For GeoFlo to download the required data, you must specify the target geographic area using a boundary shapefile for the country of interest. This shapefile, delineating national and subnational administrative boundaries, is crucial for creating download requests and feature extraction. These boundaries define regions such as states, provinces, counties, municipalities, or districts, depending on the country's administrative structure. Ensure your shapefile is accurate and corresponds to the regions you intend to analyse, as it serves as a critical input in the data pipeline.

To download subnational administrative boundaries from the Humanitarian Data Exchange (HDX), follow these steps:

1. Go to the [HDX website]("https://data.humdata.org/")
2. Use the search bar to type in keywords like "administrative boundaries" along with the name of the country you are interested in.
3. Look through the list of datasets that appear, focusing on those related to your target region. You should see a single package for several administrative boundaries. 
4. Download the data in a shp file format. 


## GeoFlo Step #1: Downloading the Data 
GeoFlo facilitates the downloading of various geospatial datasets using the Earth Engine and other data services. It is designed to be customisable via a configuration YAML file, allowing users to specify which datasets to download.

Currently, these are the data types that GeoFlo exports:
1. Landsat band data
2. ESRI land cover data
3. Open buildings dataset 
4. Microsoft buildings dataset
5. OSM data
6. Night-Time Light data 

Some of these are directly downloaded to your local machine. While the others, are downloaded using through GEE. When exporting data from GEE, it can only be exported to your Google Drive, rather than directly to your local machine. Therefore, any feature that is request from GEE will need to be directly exported from your Google Drive account once the task is complete. 

The table below shows where each dataset is exported to:

| Feature                  | Download Location       |
|--------------------------|-------------------------|
| ESRI Land Cover Data     | Google Drive (Earth Engine) |
| Building Footprints (Google & Microsoft)     | Google Drive (Earth Engine) |
| Night-Time Light Data    | Google Drive (Earth Engine) |
| Landsat Imagery          | Local PC                |
| OpenStreetMap Data       | Local PC                |


### Configuration
The script requires a YAML configuration file that specifies which datasets to download and includes additional configuration details:

```yml
earth_engine_info: 
  project_name: "YOUR_EE_PROJECT_NAME"
  drive_folder: "YOUR_DRIVE_FOLDER"

boundary_information: 
  boundary_path: "path/to/boundary.shp"

landsat_download:
  download: true
  usgs_credentials:
    username: 'your_username'
    password: 'your_password'
  query_params:
    daterange: '2023-01-01T00:00:00Z/2023-12-31T23:59:59Z'
    limit: 1000  
    query: 
      eo:cloud_cover:
        gte: 0
        lt: 5
      platform:
        in:
          - LANDSAT_9
  output_path: "path/to/landsat_data"

land_cover_download:
  download: true
  collection_id: "projects/sat-io/open-datasets/landcover/ESRI_Global-LULC_10m_TS"
  file_name: "land_cover_filename"
  year: 2023

night_time_light_download: 
  download: false
  year: 2023
  month: 6  
  ee_file_name: "ntl_filename"

osm_download: 
  download: false
  year: 2023
  country: 'country_name'
  output_path: "path/to/osm_data"

buildings_download:
  download: false
  country_iso: 'country_iso'
  ee_file_name: 'buildings_filename'
```
The config file can be found in 'data_processing\config\download_config.yml'.

### Usage
To run the script, use the following command in the terminal, specifying the path to your configuration file:

```bash
python download_data.py path/to/config.yaml
```

### Directory Structure for Downloaded Data
Ensure that all downloaded data is organised in a similar directory structure to maintain consistency and facilitate data management. Below is the recommended folder structure:

```
├───boundaries
├───buildings
│   └───2023
├───landsat
│   └───2023
│       └───utm
│          ├───T1_NDBI
│          ├───T1_NDVI
│          ├───T1_NDWI
│          ├───T1_SR_B1
│          ├───T1_SR_B2
│          ├───T1_SR_B3
│          ├───T1_SR_B4
│          ├───T1_SR_B5
│          ├───T1_SR_B6
│          ├───T1_SR_B7
│          ├───T1_ST_ATRAN
│          ├───T1_ST_B10
│          ├───T1_ST_DRAD
│          ├───T1_ST_EMIS
│          ├───T1_ST_EMSD
│          ├───T1_ST_TRAD
│          └───T1_ST_URAD
├───land_cover
│   └───2023
│       └───utm
├───ntl
│   └───2023
│       └───utm
└───osm
    └───2023
```

## GeoFlo Step #2: Preprocessing
With the data downloaded to the correct directories on your local machine, GeoFlo can now move onto preprocesssing. The `preprocessing.py` script provides functionality for preprocessing geospatial data, ensuring consistency and readiness for analysis. It includes tasks such as changing coordinate reference systems (CRS), setting no-data values, and generating index rasters. 

### Key Features

- **CRS Conversion**: Converts the CRS of raster files to a specified coordinate system, ensuring data compatibility.
- **Setting No-Data Values**: Assigns appropriate no-data values to raster files for accurate data representation. Data that comes from EE tends to have a mismatch between the meta no-data value and the actual no-data values. 
- **Index Raster Creation**: Calculates indices (e.g., NDVI, NDWI) using multiple bands from LandSat data to derive additional insights.
- **Masking**: Masks specific raster tiles based on quality assurance (QA) data or other criteria to ensure data quality.

### Usage

Ensure your configuration YAML file is properly set up with the following relevant keys:

- `crs`: The desired CRS for your processing (e.g., `EPSG:4326`).
- `base_downloads_dir`: Base directory where your data is stored.
- `delete_original_data`: Boolean indicating whether to delete original files post-processing.

To preprocess your data, run the script with your configuration file:

```bash
python data_preprocessing.py path/to/config.yaml
```
This step is essential for preparing your data for further geospatial analysis, ensuring it is in a uniform format and meets quality standards


## GeoFlo Step #3: Feature Extraction

The final step of the GeoFlo pipeline is extracting features for the administrative units of interest. Using the previously downloaded and processed data, the script utilises the shapefile for the specified administrative level boundaries from the config file. It extracts features for each polygon from all the data sources.

This feature extraction script gathers various geospatial features for administrative units to support detailed spatial analysis. It leverages multiple data sources, including land cover, Landsat, OSM, building footprints, and night-time light data.

### Key Features

- **Area Calculation**: Computes the area (in km²) for each administrative unit, essential for geographic analysis.
- **Land Cover Data**: Extracts coverage ratios for various land classes (e.g., Water, Trees) using Sentinel-2 tiles, aiding land-use planning.
- **Landsat Data**: Processes Landsat imagery to calculate mean, standard deviation, and variance for surface temperature and reflectance bands, supporting environmental monitoring.
- **OSM Features**: Analyzes OpenStreetMap data to quantify road lengths and point counts, enhancing urban planning insights.
- **Building Data**: Extracts metrics from GeoJSON files to determine building counts and density, informing infrastructure planning.
- **Night-Time Light Data**: Computes statistical measures from the VNP46A1 dataset, offering insights into human activity and light pollution.
<!-- - **Population Data**: Integrates and analyses population counts, including logarithmic transformations for demographic studies. -->

### Individual Feature Descriptions

- **Land Cover Feature Extraction**: Calculates the proportion of different land cover types within each administrative area, excluding cloud-covered pixels to ensure accuracy.

- **Landsat Band Data Extraction**: Extracts statistical features from Landsat data, providing an overview of surface conditions for each district, crucial for resource management.

- **OpenStreetMap (OSM) Feature Extraction**: Evaluates lengths of roads and rails along with points of interest, using UTM calculations for precision.

- **Building Data Extraction**: Processes building data from multiple sources to derive building count and density, supporting urban development strategies.

- **Night-Time Light (NTL) Data Extraction**: Analyses night-time light data for metrics that reveal illumination patterns, enhancing urban and environmental analysis.

This pipeline integrates these features to deliver a robust framework for geospatial analysis, supporting research across environmental, urban, and demographic domains.


### Configuration

Ensure your configuration YAML file includes the following:

```yaml
admin_information:
  admin_level: 2
  boundary_path: "path/to/admin_2_boundaries.shp"

data_information:
  base_dir: "path/to/data"
  year: 2023
  output_extracted_features_dir: "path/to/extracted_features"

existing_extracted_features:
  buildings: ""
```
The config file can be found in 'data_processing\config\feature_extraction_config.yml'.

### Usage

Ensure your configuration YAML file includes the following keys:

- `admin_information`: Contains `admin_level` and `boundary_path` for administrative data.
- `data_information`: Includes `base_dir`, `year`, and `output_extracted_features_dir`.
<!-- - `population_data`: Points to `population_count_file_path`. -->

To extract features, run the script with your configuration file:

```bash
python extract_features.py path/to/config.yml
```
This step enhances geospatial analysis by providing comprehensive feature data for each administrative unit.


## Example Use-Case: Labeling Extracted Features with Population Data
To demonstrate the versatility of the extracted features from the GeoFlo pipeline, the `label_features_with_population.py` script has been created to label each administrative unit with population data collected from HDX for the corresponding administrative units. For example, this labeled data could be used in machine learning regression tasks, where population values serve as target labels.

The `label_features_with_population.py` script, can be found [here](examples\label_features_with_population.py).

### Functionality
- Configuration-Based: Utilises a YAML configuration file to manage input paths, parameters, and settings.
- Input Data: (1) The final result of the GeoFlo pipeline - the extracted features csv file; and (2) Population data from HDX to label the appropriate administrative levels. 
Merging Process: Combines data with administrative boundaries using specific identifiers (admin codes).
Output: Produces a CSV file that labels each administrative unit with integrated features and population data.

### Usage
Prepare the `label_extracted_features_config.yml` file found [here](config\label_extracted_features_config.yml), by specifying paths to input datasets, administrative boundary levels, and output directories.

Run the script with the configuration file path as an argument.
```
python label_features_with_population.py path/to/config.yml
```
This tool adds a critical layer of demographic information to GeoFlo’s feature extraction capabilities, enhancing the pipeline’s applicability for geographic data science and policy analysis.