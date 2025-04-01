
# 📋 Data Description Documentation

## Data to Download

<div align="center">
  <img src="data_download.PNG" alt="Alt text">
  <p>Figure 1: Download process of GeoFlo</p>
</div>

### 1. Landsat Band Data:
Satellite imagery providing spectral bands for various analyses, including surface reflectance and temperature. Useful for environmental monitoring and land cover assessment.

### 2. ESRI Land Cover Data
High-resolution datasets depicting land use and cover types, such as forests, urban areas, and water bodies. Essential for land use planning and environmental studies.

### 3. Open Buildings Dataset
Contains building footprints extracted from imagery, offering insights into urban density and infrastructure. Useful for urban planning and development analysis.

### 4. Microsoft Buildings Dataset
Similar to the Open Buildings Dataset; provides detailed building footprint data derived from AI-powered imagery analysis.

### 5. OSM Data
Geographic data from OpenStreetMap, including roads, railways, points of interest, and land use information. Supports urban planning and infrastructure development.

### 6. Night-Time Light Data
Satellite imagery capturing nighttime illumination, giving insights into human activity, urbanisation, and economic development.

## Extracted Features Output 

<div align="center">
  <img src="extracted_features.PNG" alt="Alt text" width="50%">
  <p>Figure 2: Illustration of GeoFlo's feature extraction output. In this example, features have been extracted for each administrative 2 level in Mozambique.</p>
</div>

The output of the GeoFlo is a csv file that contains detailed geospatial and demographic data for various administrative units. It provides information on population, land cover proportions, surface reflectance, thermal properties, vegetation indices, and OpenStreetMap-derived features. These data points support analyses on environmental and infrastructural characteristics within specified boundaries.

Below is a table that describes each field in the extracted features csv file. 

| Data Type            | Description                                                                                           |
|----------------------|-------------------------------------------------------------------------------------------------------|
| ADM2_PT              | Administrative unit name, where 'X' indicates the administrative level. For instance, ADM2_PT represents the name of the administrative level 2 unit. |
| ADM2_PCODE           | Administrative unit code, where 'X' indicates the administrative level. For instance, ADM2_PCODE represents the code for the administrative level 2 unit. |
<!-- Population columns removed as not sure if I want it as part of the GeoFlo general pipeline -->
<!-- | T_TL                 | Total population of the administrative unit at the specified level.                                   |
| log_population       | Logarithm of the population for scale normalisation.                                                  | -->
| admin_boundary_area  | Total area of the administrative boundary in square kilometers.                                       |
| Water                | Proportion of the area covered by water bodies within each administrative unit, excluding cloud-covered pixels for accuracy. |
| Trees                | Proportion of the area covered by tree canopy within each administrative unit, excluding cloud-covered pixels for accuracy. |
| Flooded vegetation   | Proportion of the area occupied by frequently flooded vegetation within each administrative unit, excluding cloud-covered pixels for accuracy. |
| Crops                | Proportion of the area used for agriculture within each administrative unit, excluding cloud-covered pixels for accuracy. |
| Built Area           | Proportion of the area covered by buildings and infrastructure within each administrative unit, excluding cloud-covered pixels for accuracy. |
| Bare ground          | Proportion of the area consisting of exposed soil or rock within each administrative unit, excluding cloud-covered pixels for accuracy. |
| Snow/Ice             | Proportion of the area covered by snow or ice within each administrative unit, excluding cloud-covered pixels for accuracy. |
| Rangeland            | Proportion of the area used for grazing within each administrative unit, excluding cloud-covered pixels for accuracy. |
| SR_B1_mean           | Mean surface reflectance value for spectral band 1.                                                   |
| SR_B1_std            | Standard deviation of surface reflectance for spectral band 1.                                        |
| SR_B1_var            | Variance of surface reflectance for spectral band 1.                                                  |
| SR_B2_mean           | Mean surface reflectance value for spectral band 2.                                                   |
| SR_B2_std            | Standard deviation of surface reflectance for spectral band 2.                                        |
| SR_B2_var            | Variance of surface reflectance for spectral band 2.                                                  |
| SR_B3_mean           | Mean surface reflectance value for spectral band 3.                                                   |
| SR_B3_std            | Standard deviation of surface reflectance for spectral band 3.                                        |
| SR_B3_var            | Variance of surface reflectance for spectral band 3.                                                  |
| SR_B4_mean           | Mean surface reflectance value for spectral band 4.                                                   |
| SR_B4_std            | Standard deviation of surface reflectance for spectral band 4.                                        |
| SR_B4_var            | Variance of surface reflectance for spectral band 4.                                                  |
| SR_B5_mean           | Mean surface reflectance value for spectral band 5.                                                   |
| SR_B5_std            | Standard deviation of surface reflectance for spectral band 5.                                        |
| SR_B5_var            | Variance of surface reflectance for spectral band 5.                                                  |
| SR_B6_mean           | Mean surface reflectance value for spectral band 6.                                                   |
| SR_B6_std            | Standard deviation of surface reflectance for spectral band 6.                                        |
| SR_B6_var            | Variance of surface reflectance for spectral band 6.                                                  |
| SR_B7_mean           | Mean surface reflectance value for spectral band 7.                                                   |
| SR_B7_std            | Standard deviation of surface reflectance for spectral band 7.                                        |
| SR_B7_var            | Variance of surface reflectance for spectral band 7.                                                  |
| ST_B10_mean          | Mean thermal band data for surface temperature calculations.                                          |
| ST_B10_std           | Standard deviation of thermal band data.                                                              |
| ST_B10_var           | Variance of thermal band data.                                                                        |
| ST_ATRAN_mean        | Mean atmospheric transmittance value relevant to surface temperature.                                 |
| ST_ATRAN_std         | Standard deviation of atmospheric transmittance.                                                      |
| ST_ATRAN_var         | Variance of atmospheric transmittance.                                                                |
| ST_DRAD_mean         | Mean downward radiance at the surface.                                                                |
| ST_DRAD_std          | Standard deviation of downward radiance.                                                              |
| ST_DRAD_var          | Variance of downward radiance.                                                                        |
| ST_TRAD_mean         | Mean thermal radiance from the surface.                                                               |
| ST_TRAD_std          | Standard deviation of thermal radiance from the surface.                                              |
| ST_TRAD_var          | Variance of thermal radiance from the surface.                                                        |
| ST_URAD_mean         | Mean upward radiance leaving the ground.                                                              |
| ST_URAD_std          | Standard deviation of upward radiance.                                                                |
| ST_URAD_var          | Variance of upward radiance.                                                                          |
| ST_EMIS_mean         | Mean surface emissivity indicating efficiency of emitting thermal radiation.                          |
| ST_EMIS_std          | Standard deviation of surface emissivity.                                                             |
| ST_EMIS_var          | Variance of surface emissivity.                                                                       |
| ST_EMSD_mean         | Mean emissivity standard deviation providing emissivity variability.                                  |
| ST_EMSD_std          | Standard deviation of emissivity standard deviation.                                                  |
| ST_EMSD_var          | Variance of emissivity standard deviation.                                                            |
| NDVI_mean            | Mean Normalized Difference Vegetation Index measuring vegetation health.                              |
| NDVI_std             | Standard deviation of NDVI.                                                                           |
| NDVI_var             | Variance of NDVI.                                                                                     |
| NDWI_mean            | Mean Normalized Difference Water Index used to monitor water content.                                 |
| NDWI_std             | Standard deviation of NDWI.                                                                           |
| NDWI_var             | Variance of NDWI.                                                                                     |
| NDBI_mean            | Mean Normalized Difference Built-up Index indicating built-up areas.                                  |
| NDBI_std             | Standard deviation of NDBI.                                                                           |
| NDBI_var             | Variance of NDBI.                                                                                     |
| osm_traffic          | Traffic data derived from OpenStreetMap.                                                              |
| osm_transport        | Transport network data from OpenStreetMap.                                                            |
| osm_places           | Location data for places from OpenStreetMap.                                                          |
| osm_pofw             | Points of worship identified in OpenStreetMap.                                                        |
| osm_pois             | Points of interest from OpenStreetMap.                                                                |
| osm_railways         | Railway data from OpenStreetMap.                                                                      |
| osm_roads            | Road network data from OpenStreetMap.                                                                 |
| building_count       | Total number of buildings within the unit.                                                            |
| building_density_km2 | Density of buildings per square kilometer.                                                            |
