import os
import re
import logging
import yaml
import pandas as pd
import geopandas as gpd
from shapely.geometry import MultiPolygon

logger = logging.getLogger(__name__)


def _get_admin_level_path(template_path: str, level: int) -> str:
    """
    Derives an admin level path from the template by replacing the level digit.

    The template is expected to contain 'adm1' (or similar single-digit admin
    level) in the filename, which is replaced with the target level.

    Args:
        template_path: Path string containing 'adm1' as a placeholder.
        level: Target admin level integer to substitute in.

    Returns:
        Path string with the admin level substituted.
    """
    basename = os.path.basename(template_path)
    dirname = os.path.dirname(template_path)
    new_basename = re.sub(r'(adm)\d', rf'\g<1>{level}', basename)
    return os.path.join(dirname, new_basename)


def _get_fixed_output_path(original_path: str) -> str:
    """
    Constructs an output path for the fixed boundary file by inserting
    '_fixed' before the file extension.

    Args:
        original_path: Original shapefile path.

    Returns:
        New path with '_fixed' suffix before the extension.
    """
    root, ext = os.path.splitext(original_path)
    return f"{root}_fixed{ext}"


def _rename_duplicate_pcodes(gdf: gpd.GeoDataFrame, pcode_col: str) -> tuple[gpd.GeoDataFrame, dict]:
    """
    Detects PCODEs with multiple polygon rows and renames them with _00, _01
    suffixes ordered by area descending (largest = _00).

    Args:
        gdf: GeoDataFrame to check and fix.
        pcode_col: Name of the PCODE column.

    Returns:
        Tuple of (fixed GeoDataFrame, rename_map dict of old->new PCODEs).
    """
    gdf = gdf.copy()
    counts = gdf[pcode_col].value_counts()
    duplicate_pcodes = counts[counts > 1].index.tolist()

    rename_map = {}

    if not duplicate_pcodes:
        return gdf, rename_map

    gdf_projected = gdf.to_crs("EPSG:6933")

    for pcode in duplicate_pcodes:
        mask = gdf[pcode_col] == pcode
        indices = gdf[mask].index.tolist()

        areas = gdf_projected.loc[indices, 'geometry'].area
        sorted_indices = areas.sort_values(ascending=False).index.tolist()

        new_pcodes = {idx: f"{pcode}_{i:02d}" for i, idx in enumerate(sorted_indices)}
        rename_map[pcode] = new_pcodes

        for idx, new_pcode in new_pcodes.items():
            gdf.at[idx, pcode_col] = new_pcode

        logger.warning(
            f"⚠ Duplicate PCODE detected: '{pcode}' had {len(indices)} polygon rows. "
            f"Renamed to: {list(new_pcodes.values())}"
        )

    return gdf, rename_map


def _explode_multipolygon_rows(gdf: gpd.GeoDataFrame, pcode_col: str) -> tuple[gpd.GeoDataFrame, dict]:
    """
    Detects single rows with MultiPolygon geometries and explodes them into
    separate rows, one per polygon part, with _00, _01 suffixes ordered by
    area descending (largest = _00).

    This handles the case where a single administrative unit is represented
    as one row with a MultiPolygon geometry — as opposed to multiple rows
    with the same PCODE, which is handled by _rename_duplicate_pcodes.

    Args:
        gdf: GeoDataFrame to check and fix.
        pcode_col: Name of the PCODE column.

    Returns:
        Tuple of (fixed GeoDataFrame, rename_map dict of old->new PCODEs).
    """
    gdf = gdf.copy()

    # Find single rows with MultiPolygon geometry
    multi_mask = gdf.geometry.apply(
        lambda x: isinstance(x, MultiPolygon) and len(x.geoms) > 1
    )
    multi_rows = gdf[multi_mask]

    if multi_rows.empty:
        return gdf, {}

    rename_map = {}
    rows_to_add = []
    indices_to_drop = []

    gdf_projected = gdf.to_crs("EPSG:6933")

    for idx, row in multi_rows.iterrows():
        pcode = row[pcode_col]
        parts = list(row.geometry.geoms)

        # Sort parts by area descending so largest gets _00
        projected_parts = list(gdf_projected.loc[idx].geometry.geoms)
        sorted_parts = sorted(
            zip(projected_parts, parts),
            key=lambda x: x[0].area,
            reverse=True
        )

        new_pcodes = []
        for i, (_, part_geom) in enumerate(sorted_parts):
            new_pcode = f"{pcode}_{i:02d}"
            new_pcodes.append(new_pcode)

            new_row = row.copy()
            new_row[pcode_col] = new_pcode
            new_row['geometry'] = part_geom
            rows_to_add.append(new_row)

        rename_map[pcode] = new_pcodes
        indices_to_drop.append(idx)

        logger.warning(
            f"⚠ MultiPolygon geometry detected: '{pcode}' had {len(parts)} parts. "
            f"Exploded to: {new_pcodes}"
        )

    # Drop original MultiPolygon rows and append exploded single-polygon rows
    gdf = gdf.drop(index=indices_to_drop)
    new_rows_gdf = gpd.GeoDataFrame(rows_to_add, crs=gdf.crs)
    gdf = gpd.GeoDataFrame(
        pd.concat([gdf, new_rows_gdf], ignore_index=True),
        crs=gdf.crs
    )

    logger.info(
        f"  Exploded {len(indices_to_drop)} MultiPolygon row(s) into "
        f"{sum(len(v) for v in rename_map.values())} single-polygon rows."
    )

    return gdf, rename_map


def _reassign_child_parent_pcodes(
    child_gdf: gpd.GeoDataFrame,
    parent_gdf: gpd.GeoDataFrame,
    parent_pcode_col: str,
    child_parent_pcode_col: str,
    affected_pcodes: set
) -> gpd.GeoDataFrame:
    """
    For affected parent PCODEs (those that were renamed or exploded), reassigns
    the parent PCODE column in the child GDF using spatial join with largest
    overlap.

    Only children whose inherited parent PCODE is in affected_pcodes are
    updated — unaffected children are left untouched.

    Args:
        child_gdf: Child level GeoDataFrame (e.g. ADM4).
        parent_gdf: Parent level GeoDataFrame with corrected PCODEs (e.g. ADM3).
        parent_pcode_col: PCODE column name in the parent GDF.
        child_parent_pcode_col: Column in child GDF that references the parent PCODE.
        affected_pcodes: Set of original (pre-rename) PCODEs that were duplicated
                         or exploded.

    Returns:
        Child GeoDataFrame with corrected parent PCODE column.
    """
    child_gdf = child_gdf.copy()

    affected_mask = child_gdf[child_parent_pcode_col].isin(affected_pcodes)
    affected_children = child_gdf[affected_mask].copy()

    if affected_children.empty:
        return child_gdf

    logger.info(
        f"  Reassigning {len(affected_children)} child polygons via spatial join "
        f"(largest overlap) for parent PCODEs: {affected_pcodes}"
    )

    crs = "EPSG:6933"
    affected_children_proj = affected_children.to_crs(crs)
    parent_proj = parent_gdf.to_crs(crs)

    renamed_parents = parent_proj[
        parent_proj[parent_pcode_col].str.extract(r'^(.+)_\d{2}$', expand=False)
        .isin(affected_pcodes)
    ]

    affected_children_proj['geometry'] = affected_children_proj.geometry.buffer(0)
    renamed_parents = renamed_parents.copy()
    renamed_parents['geometry'] = renamed_parents.geometry.buffer(0)

    joined = gpd.overlay(
        affected_children_proj.reset_index()[['index', 'geometry']],
        renamed_parents[[parent_pcode_col, 'geometry']],
        how='intersection',
        keep_geom_type=False
    )

    if joined.empty:
        logger.warning(
            "  ⚠ No intersections found during child reassignment — "
            "child parent PCODEs left unchanged for affected rows."
        )
        return child_gdf

    joined['intersection_area'] = joined.geometry.area
    best_match = (
        joined.sort_values('intersection_area', ascending=False)
        .drop_duplicates(subset='index', keep='first')
        .set_index('index')
    )

    for child_idx, row in best_match.iterrows():
        new_parent_pcode = row[parent_pcode_col]
        old_parent_pcode = child_gdf.at[child_idx, child_parent_pcode_col]
        child_gdf.at[child_idx, child_parent_pcode_col] = new_parent_pcode
        logger.info(
            f"    Child index {child_idx}: {child_parent_pcode_col} "
            f"'{old_parent_pcode}' → '{new_parent_pcode}'"
        )

    return child_gdf


def fix_and_save_boundary_files(config: dict, config_file_path: str) -> tuple[dict, str]:
    """
    Pre-flight boundary validation and repair for GeoFlo.

    For each admin level present in the config, loads the boundary shapefile
    and applies two checks:

    1. Duplicate PCODE rows: PCODEs with multiple polygon rows are renamed
       with _00/_01 suffixes (largest area first).
    2. MultiPolygon geometries: Single rows with MultiPolygon geometries are
       exploded into separate single-polygon rows with _00/_01 suffixes
       (largest area first).

    If multiple levels are present, child GDFs have their parent PCODE column
    reassigned via spatial containment (largest overlap) for any affected units
    from either check.

    If any fixes are made:
      - The original admin_level_path is preserved as original_admin_level_path
        in the config for reference.
      - admin_level_path is updated to point to the fixed file template.
      - A new '_fixed.yaml' config file is written to disk.
      - The returned config_file_path points to the fixed YAML.

    If no fixes are needed, config and config_file_path are returned unchanged.
    Original boundary files are never modified.

    Args:
        config: GeoFlo config dict loaded from YAML.
        config_file_path: Path to the original YAML config file.

    Returns:
        Tuple of (updated config dict, config file path).
    """
    import pandas as pd

    template_path = config['boundary_information']['admin_level_path']

    all_levels = set()
    for section in config.values():
        if isinstance(section, dict) and 'admin_levels' in section:
            all_levels.update(section['admin_levels'])

    if not all_levels:
        logger.info("No admin levels found in config — skipping boundary fix.")
        return config, config_file_path

    levels = sorted(all_levels)
    logger.info("=" * 80)
    logger.info("BOUNDARY PRE-FLIGHT VALIDATION")
    logger.info("=" * 80)
    logger.info(f"Checking admin levels: {levels}")

    # Load all boundary GDFs
    level_paths = {}
    gdfs = {}
    for level in levels:
        path = _get_admin_level_path(template_path, level)
        level_paths[level] = path
        logger.info(f"Loading ADM{level} boundary: {path}")
        try:
            gdfs[level] = gpd.read_file(path)
            logger.info(f"  ✓ Loaded {len(gdfs[level])} polygons")
        except Exception as e:
            logger.error(f"  ✗ Failed to load ADM{level} boundary: {e}")
            raise

    # Step 1: rename duplicate PCODE rows at each level
    rename_maps = {}
    for level in levels:
        pcode_col = f"ADM{level}_PCODE"
        logger.info(f"Checking ADM{level} for duplicate PCODE rows (column: {pcode_col})...")

        fixed_gdf, rename_map = _rename_duplicate_pcodes(gdfs[level], pcode_col)
        gdfs[level] = fixed_gdf
        rename_maps[level] = rename_map

        if not rename_map:
            logger.info(f"  ✓ No duplicate PCODE rows found at ADM{level}")

    # Step 2: explode single-row MultiPolygon geometries at each level
    explode_maps = {}
    for level in levels:
        pcode_col = f"ADM{level}_PCODE"
        logger.info(f"Checking ADM{level} for single-row MultiPolygon geometries...")

        fixed_gdf, explode_map = _explode_multipolygon_rows(gdfs[level], pcode_col)
        gdfs[level] = fixed_gdf
        explode_maps[level] = explode_map

        if not explode_map:
            logger.info(f"  ✓ No single-row MultiPolygon geometries found at ADM{level}")

    # Step 3: reassign parent PCODEs in child GDFs for anything affected by
        # either check (duplicate rows or exploded MultiPolygons), or any stale
        # parent references left over from previous partial runs
        child_modified_levels = set()
        for i in range(len(levels) - 1):
            parent_level = levels[i]
            child_level = levels[i + 1]

            parent_pcode_col = f"ADM{parent_level}_PCODE"
            child_parent_pcode_col = f"ADM{parent_level}_PCODE"

            # Combine affected PCODEs from both checks at parent level
            affected_pcodes = (
                set(rename_maps[parent_level].keys()) |
                set(explode_maps[parent_level].keys())
            )

            # Also catch any stale parent references from previous partial runs —
            # i.e. child rows whose parent PCODE no longer exists in the current
            # (possibly already-fixed) parent GDF
            valid_parent_pcodes = set(gdfs[parent_level][parent_pcode_col].unique())
            stale_in_child = set(
                gdfs[child_level][child_parent_pcode_col][
                    ~gdfs[child_level][child_parent_pcode_col].isin(valid_parent_pcodes)
                ].unique()
            )

            if stale_in_child:
                logger.warning(
                    f"⚠ Found {len(stale_in_child)} stale ADM{parent_level} parent "
                    f"PCODE(s) in ADM{child_level} from a previous partial run: "
                    f"{stale_in_child}"
                )
                affected_pcodes = affected_pcodes | stale_in_child

            if not affected_pcodes:
                continue

            logger.info(
                f"Reassigning ADM{parent_level} PCODEs in ADM{child_level} "
                f"for {len(affected_pcodes)} affected unit(s)..."
            )

            gdfs[child_level] = _reassign_child_parent_pcodes(
                child_gdf=gdfs[child_level],
                parent_gdf=gdfs[parent_level],
                parent_pcode_col=parent_pcode_col,
                child_parent_pcode_col=child_parent_pcode_col,
                affected_pcodes=affected_pcodes
            )
            child_modified_levels.add(child_level)

    # Step 4: save fixed shapefiles for any level that was modified
    any_fixed = (
        any(rename_maps[level] for level in levels) or
        any(explode_maps[level] for level in levels) or
        bool(child_modified_levels)
    )

    for level in levels:
        if rename_maps[level] or explode_maps[level] or level in child_modified_levels:
            original_path = level_paths[level]
            fixed_path = _get_fixed_output_path(original_path)
            logger.info(f"Saving fixed ADM{level} boundary to: {fixed_path}")
            gdfs[level].to_file(fixed_path)
            logger.info(f"  ✓ Saved")

    if not any_fixed:
        logger.info("✓ All boundary files passed validation — no fixes required.")
        logger.info("=" * 80)
        return config, config_file_path

    # If child was fixed but parent was not, copy parent as _fixed so template resolves
    parent_level = min(levels)
    if not (rename_maps[parent_level] or explode_maps[parent_level]):
        original_parent_path = level_paths[parent_level]
        fixed_parent_path = _get_fixed_output_path(original_parent_path)
        if not os.path.exists(fixed_parent_path):
            import shutil
            shutil.copy(original_parent_path, fixed_parent_path)
            # Also copy companion files (.dbf, .shx, .prj, .cpg)
            for ext in ['.dbf', '.shx', '.prj', '.cpg']:
                src = original_parent_path.replace('.shp', ext)
                dst = fixed_parent_path.replace('.shp', ext)
                if os.path.exists(src):
                    shutil.copy(src, dst)
            logger.info(f"Copied unmodified ADM{parent_level} as fixed: {fixed_parent_path}")

    # Step 5: update config in memory
    original_template = config['boundary_information']['admin_level_path']
    fixed_template = _get_fixed_output_path(original_template)

    config['boundary_information']['original_admin_level_path'] = original_template
    config['boundary_information']['admin_level_path'] = fixed_template

    logger.info(f"Config updated:")
    logger.info(f"  original_admin_level_path: {original_template}")
    logger.info(f"  admin_level_path (fixed):  {fixed_template}")

    # Step 6: write fixed config YAML to disk
    fixed_config_path = config_file_path.replace('.yaml', '_fixed.yaml').replace('.yml', '_fixed.yml')
    with open(fixed_config_path, 'w') as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
    logger.info(f"✓ Fixed config written to: {fixed_config_path}")
    logger.info("✓ Boundary pre-flight complete. Fixed files saved and config updated.")
    logger.info("=" * 80)

    return config, fixed_config_path