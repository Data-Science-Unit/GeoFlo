# GeoFlo

Automated pipeline for downloading and extracting geospatial features from Earth observation data at administrative boundary levels.

## Quick Start

### 1. Setup Environment

```bash
conda create --name geoflo python=3.9
conda activate geoflo
conda install -c conda-forge geospatial earthengine-api geopandas rasterio pyyaml
```

### 2. Register for Google Earth Engine

- Sign up at [earthengine.google.com](https://earthengine.google.com/)
- Create a cloud project at [code.earthengine.google.com/register](https://code.earthengine.google.com/register)

### 3. Get Administrative Boundaries

Download boundary shapefiles from [Humanitarian Data Exchange](https://data.humdata.org/) for your country of interest.

## Usage

### Step 1: Configure

Edit `config/download_config.yml`:

```yaml
earth_engine_info:
  project_name: "your-gee-project-name"
  drive_folder: "earthengine"

boundary_information:
  boundary_path: "path/to/admin_boundaries.shp"

country_iso: "ISO3"
year: 2023

# Enable/disable data sources
landsat_download:
  download: true
  admin_levels: [1, 2]

land_class_download:
  download: true
  admin_levels: [1, 2]

buildings_download:
  download: true
  admin_levels: [1, 2]

night_time_light_download:
  download: true
  admin_levels: [1, 2]

osm_download:
  download: true
  output_path: "data/osm"
```

### Step 2: Download Data

```bash
python data_download.py config/download_config.yml
```

**Important**: All data except OSM exports to Google Drive via Earth Engine. Download these files from your Google Drive to your local machine. Check [Earth Engine Tasks](https://code.earthengine.google.com/tasks) for export progress.

### Step 3: Preprocess Data

```bash
python data_preprocessing.py config/download_config.yml
```

### Step 4: Extract Features

Edit `config/feature_extraction_config.yml`:

```yaml
admin_information:
  admin_level: 2
  boundary_path: "path/to/admin_2_boundaries.shp"
  admin_code_column: "ADM2_PCODE"
  admin_name_column: "ADM2_PT"

data_information:
  base_dir: "data"
  year: 2023
  output_extracted_features_dir: "outputs"
```

Run extraction:

```bash
python create_admin_features.py config/feature_extraction_config.yml
```

## Output

A CSV file containing 70+ features per administrative unit:
- Land cover proportions (8 classes)
- Landsat spectral and thermal statistics (60+ features)
- Building count and density
- OpenStreetMap infrastructure metrics (7 features)

Output location: `outputs/admin_X_extracted_features.csv`

## Data Sources

- **Landsat 9**: Surface reflectance and thermal bands
- **ESRI Land Cover**: 10m land use classification
- **VIIRS Night-Time Lights**: Monthly radiance data
- **Building Footprints**: Google Open Buildings and Microsoft footprints
- **OpenStreetMap**: Roads, railways, and points of interest

## License

MIT License - see [LICENSE](LICENSE) file.