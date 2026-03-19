# GeoFlo — Extracted Features Data Description

This document describes the features extracted by the GeoFlo pipeline. The output is a CSV file with one row per administrative unit and one column per feature. The pipeline can be run at any administrative level and for any country, provided the appropriate boundary shapefiles and data sources are configured.

---

## Administrative Identifiers

These columns identify each administrative unit and are present in all output files.

| Column | Description |
|---|---|
| `ADM{level}_PT` | Name of the administrative unit |
| `ADM{level}_PCODE` | Unique administrative unit code, used as the join key throughout the pipeline |

---

## Area

Derived from the administrative boundary shapefiles. Area is computed by reprojecting each boundary geometry into its local UTM zone before calculating, ensuring accurate measurements regardless of geographic location.

| Column | Description | Unit |
|---|---|---|
| `admin_boundary_area` | Area of the administrative unit | km² |

---

## Landsat Spectral Indices

Derived from Landsat satellite imagery via Google Earth Engine. Each index captures a different aspect of land surface characteristics, summarised per admin unit as a mean and standard deviation across all pixels within the boundary.

| Column | Description | Range |
|---|---|---|
| `NDBI_mean` | Mean Normalised Difference Built-up Index — higher values indicate more built-up/urban land | -1 to 1 |
| `NDBI_stdDev` | Spatial variability of NDBI within the admin unit | ≥ 0 |
| `NDVI_mean` | Mean Normalised Difference Vegetation Index — higher values indicate denser vegetation | -1 to 1 |
| `NDVI_stdDev` | Spatial variability of NDVI within the admin unit | ≥ 0 |
| `NDWI_mean` | Mean Normalised Difference Water Index — higher values indicate more surface water | -1 to 1 |
| `NDWI_stdDev` | Spatial variability of NDWI within the admin unit | ≥ 0 |

---

## Land Cover

Derived from the ESRI Annual Land Cover dataset via Google Earth Engine. Each column represents the **proportion** of the admin unit covered by that land cover class, so all class columns sum to approximately 1.

| Column | Description |
|---|---|
| `Bare ground` | Proportion of bare soil or rock with no vegetation |
| `Built Area` | Proportion of impervious surfaces — buildings, roads, urban land |
| `Crops` | Proportion of cultivated cropland |
| `Flooded vegetation` | Proportion of vegetation in or near flooded areas (e.g. mangroves, wetlands) |
| `Rangeland` | Proportion of shrubs, grassland and other non-tree vegetation |
| `Snow/Ice` | Proportion of snow or ice cover |
| `Trees` | Proportion of tree cover (forest, woodland, etc.) |
| `Water` | Proportion of open water bodies |

---

## Night Time Lights (NTL)

Derived from annual night time light composites via Google Earth Engine. Captures electrification and economic activity levels across the admin unit.

| Column | Description |
|---|---|
| `NTL_mean` | Mean night time light radiance across the admin unit |
| `NTL_stdDev` | Spatial variability of night time light radiance within the admin unit |

---

## Building Footprints

Derived from the VIDA building footprint dataset via Google Earth Engine. Captures the scale and extent of the built environment within each admin unit.

| Column | Description | Unit |
|---|---|---|
| `building_area_m2` | Total footprint area of all buildings within the admin unit | m² |
| `building_count` | Total number of building footprints within the admin unit | count |

---

## OpenStreetMap (OSM) Features

Derived from OSM shapefiles clipped to each admin unit boundary. Point-based features are counts of mapped features; road and railway features are total lengths.

### Point / Area Counts

| Column | OSM Layer | Description |
|---|---|---|
| `osm_traffic` | `gis_osm_traffic_*` | Count of traffic-related features (e.g. fuel stations, parking) |
| `osm_transport` | `gis_osm_transport_*` | Count of transport facilities (e.g. bus stops, airports) |
| `osm_places` | `gis_osm_places_*` | Count of named places (e.g. towns, villages, suburbs) |
| `osm_pofw` | `gis_osm_pofw_*` | Count of places of worship |
| `osm_pois` | `gis_osm_pois_*` | Count of points of interest (e.g. schools, hospitals, shops) |

Each OSM count feature aggregates both the polygon (`_a_free_1.shp`) and point (`_free_1.shp`) versions of the layer.

### Length Features

| Column | OSM Layer | Description | Unit |
|---|---|---|---|
| `osm_railways` | `gis_osm_railways_free_1.shp` | Total length of railway lines within the admin unit | km |
| `osm_roads` | `gis_osm_roads_free_1.shp` | Total length of roads within the admin unit | km |

Road and railway lengths are calculated by clipping the OSM geometries to each admin boundary and reprojecting into the local UTM zone for accurate distance measurement.

---

## Notes

- The same feature set is produced at any administrative level specified in the config. Running at a finer admin level will produce more rows with smaller geographic units.
- OSM data quality varies by country and region. Rural or less-mapped areas may have lower OSM feature counts that reflect mapping coverage rather than true absence of features.
- Building footprint data is derived from satellite imagery and may include errors or omissions in dense urban or heavily vegetated areas.
- Land cover proportions may not sum to exactly 1 in all cases due to rounding or unclassified pixels.
- Night time light values are unitless radiance composites and are best interpreted comparatively across admin units rather than as absolute measures.
