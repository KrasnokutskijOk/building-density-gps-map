import time
import geopandas as gpd
import imports
from preprocess_data import preprocess_data
from shapely.ops import unary_union

# Geometry cleaning helpers
try:
    from shapely.ops import make_valid as _shapely_make_valid
except Exception:
    _shapely_make_valid = None


def _make_valid_safe(geom):
    if geom is None:
        return geom
    try:
        if _shapely_make_valid is not None:
            return _shapely_make_valid(geom)
        if not geom.is_valid:
            return geom.buffer(0)
        return geom
    except Exception:
        return geom


def sanitize_gdf(gdf, keep_geom_types=None, explode_multi=True, name="gdf"):
    """Clean geometries: drop null/empty, make valid, explode multiparts, filter by geometry type.

    Returns a cleaned GeoDataFrame (may be empty). Logs counts of removed/kept geometries.
    """
    if gdf is None:
        imports.logging.info("%s: input is None, skipping sanitization", name)
        return None

    initial = len(gdf)
    
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notnull()].copy()
    nonempty = len(gdf)

    if nonempty == 0:
        imports.logging.info("%s: no valid geometries after dropping empty/null (initial=%d)", name, initial)
        return gdf

    gdf["geometry"] = gdf.geometry.map(_make_valid_safe)

  
    if explode_multi:
        try:
            gdf = gdf.explode(index_parts=False).reset_index(drop=True)
        except TypeError:
            # older geopandas versions
            gdf = gdf.explode().reset_index(drop=True)

    # Filter by geometry types if provided
    if keep_geom_types is not None:
        before_filter = len(gdf)
        mask = gdf.geometry.type.isin(list(keep_geom_types))
        gdf = gdf[mask].copy()
        kept = len(gdf)
        imports.logging.info("%s: initial=%d nonempty=%d after_type_filter=%d", name, initial, nonempty, kept)
    else:
        imports.logging.info("%s: initial=%d nonempty=%d kept=%d", name, initial, nonempty, len(gdf))

    return gdf


def _empty_gdf(crs):
    return imports.gpd.GeoDataFrame(geometry=[], crs=crs)


def _safe_geodataframe(gdf, crs, name="gdf"):
    if gdf is None:
        imports.logging.info("%s: input is None, replacing with empty GeoDataFrame", name)
        return _empty_gdf(crs)
    if getattr(gdf, "crs", None) is None:
        try:
            return gdf.set_crs(crs, allow_override=True)
        except Exception:
            imports.logging.warning("%s: unable to set CRS, leaving as-is", name)
            return gdf
    return gdf


def normalize(series):
    """
    Normalize a series to [0, 1].
    
    Args:
        series (pd.Series): Input series.
    
    Returns:
        pd.Series: Normalized series.
    """
    min_val, max_val = series.min(), series.max()
    return (series - min_val) / (max_val - min_val + 1e-9)

def calculate_scores(grid, buildings, edges, accessibility):
    """
    Calculate metrics for each grid cell. Optimized by clipping data to grid bounds.
    
    Args:
        grid (gpd.GeoDataFrame): Grid.
        buildings (gpd.GeoDataFrame): Buildings.
        edges (gpd.GeoDataFrame): Edges.
        accessibility (gpd.GeoDataFrame or None): Accessibility.
    
    Returns:
        gpd.GeoDataFrame: Grid with scores.
    """
    t_total = time.perf_counter()

    target_crs = grid.crs
    grid = sanitize_gdf(grid, keep_geom_types={"Polygon", "MultiPolygon"}, explode_multi=False, name="grid")
    if grid.empty:
        raise ValueError("Grid is empty or invalid after sanitization.")

    buildings = _safe_geodataframe(buildings, target_crs, name="buildings")
    edges = _safe_geodataframe(edges, target_crs, name="edges")
    accessibility = _safe_geodataframe(accessibility, target_crs, name="accessibility")

    buildings, edges, accessibility = preprocess_data(buildings, edges, accessibility, target_crs)

    # Ensure grid has integer ids for joins
    if "cell_id" not in grid.columns:
        grid = grid.reset_index(drop=True).copy()
        grid["cell_id"] = imports.np.arange(len(grid), dtype=int)

    grid_union = imports.unary_union(grid.geometry)
    if getattr(grid_union, "is_empty", False):
        imports.logging.warning("Grid union is empty; skipping spatial metrics and setting scores to zero.")
        grid["building_area"] = 0
        grid["street_length"] = 0
        grid["accessibility_count"] = 0
        grid["building_coverage"] = 0
        grid["building_score"] = 0
        grid["street_score"] = 0
        grid["accessibility_score"] = 0
        grid["gps_risk_score"] = (
            0.6 * grid["building_score"] +
            0.3 * (1 - grid["street_score"]) +
            0.1 * (1 - grid["accessibility_score"]) 
        )
        return grid

    buildings = buildings[buildings.intersects(grid_union)].copy()
    buildings = sanitize_gdf(buildings, keep_geom_types={"Polygon", "MultiPolygon"}, explode_multi=True, name="buildings")

    edges = edges[edges.intersects(grid_union)].copy()
    edges = sanitize_gdf(edges, keep_geom_types={"LineString", "MultiLineString"}, explode_multi=True, name="edges")

    accessibility = accessibility[accessibility.intersects(grid_union)].copy()
    accessibility = sanitize_gdf(accessibility, keep_geom_types={"Point", "MultiPoint"}, explode_multi=True, name="accessibility")

  
    t0 = time.perf_counter()
    if len(buildings) == 0:
        grid["building_area"] = 0
    else:
        b_inter = gpd.overlay(
            buildings[["geometry"]],
            grid[["cell_id", "geometry"]],
            how="intersection",
            keep_geom_type=True
        )
        area_series = (
            b_inter.groupby("cell_id")["geometry"]
            .apply(lambda geoms: unary_union(geoms).area)
        )
        grid["building_area"] = grid["cell_id"].map(area_series).fillna(0)
        del b_inter, area_series
    imports.logging.info("Computed building areas in %.2fs", time.perf_counter() - t0)

    grid["cell_area"] = grid.geometry.area
    grid["building_coverage"] = (grid["building_area"] / grid["cell_area"].replace(0, imports.np.nan)).fillna(0).clip(0, 1)
    grid["building_score"] = normalize(grid["building_coverage"])

    t0 = time.perf_counter()
    if len(edges) == 0:
        grid["street_length"] = 0
    else:
        e_inter = gpd.overlay(edges[["geometry"]], grid[["cell_id", "geometry"]], how="intersection")
        e_inter["length"] = e_inter.geometry.length
        street_series = e_inter.groupby("cell_id")["length"].sum()
        grid["street_length"] = grid["cell_id"].map(street_series).fillna(0)
        del e_inter, street_series
    imports.logging.info("Computed street lengths in %.2fs", time.perf_counter() - t0)
    grid["street_score"] = normalize(grid["street_length"])

    if accessibility is not None and len(accessibility) > 0:
        t0 = time.perf_counter()
        try:
            acc_join = gpd.sjoin(accessibility[["geometry"]], grid[["cell_id", "geometry"]], how="inner", predicate="within")
        except TypeError:
            acc_join = gpd.sjoin(accessibility[["geometry"]], grid[["cell_id", "geometry"]], how="inner", op="within")
        acc_counts = acc_join.groupby("cell_id").size()
        grid["accessibility_count"] = grid["cell_id"].map(acc_counts).fillna(0).astype(int)
        grid["accessibility_score"] = normalize(grid["accessibility_count"])
        del acc_join, acc_counts
        imports.logging.info("Computed accessibility counts in %.2fs", time.perf_counter() - t0)
    else:
        grid["accessibility_count"] = 0
        grid["accessibility_score"] = 0

    grid["gps_risk_score"] = (
        0.6 * grid["building_score"] +
        0.3 * (1 - grid["street_score"]) +
        0.1 * (1 - grid["accessibility_score"]) 
    )

    imports.logging.info("Calculated all scores in %.2fs", time.perf_counter() - t_total)
    return grid