from shapely.geometry import box, Polygon
import numpy as np
import time
import geopandas as gpd
import imports


def build_grid(area_polygon, cell_size_m=250):
    """Build a metric grid clipped to the input polygon using vectorized ops.

    - Projects the area to an appropriate UTM CRS for metric distances.
    - Builds a regular grid with NumPy (fast) and clips cells to the area polygon
      using vectorized GeoPandas operations (uses spatial index internally).

    Returns a GeoDataFrame in the metric CRS with a `cell_id` integer column.
    """
    t0 = time.perf_counter()

    area_gdf = gpd.GeoDataFrame(geometry=[area_polygon], crs="EPSG:4326")
    utm = area_gdf.estimate_utm_crs()
    area_m = area_gdf.to_crs(utm)

    polygon = area_m.geometry.iloc[0]

    minx, miny, maxx, maxy = polygon.bounds

    xs = np.arange(minx, maxx, cell_size_m)
    ys = np.arange(miny, maxy, cell_size_m)

    boxes = [box(x, y, x + cell_size_m, y + cell_size_m) for x in xs for y in ys]

    cells = gpd.GeoDataFrame(geometry=boxes, crs=utm)

    cells = cells[cells.intersects(polygon)].copy()

    # Clip to polygon to get exact cell geometries
    cells["geometry"] = cells.geometry.intersection(polygon)

    cells.reset_index(drop=True, inplace=True)
    cells["cell_id"] = np.arange(len(cells), dtype=int)

    imports.logging.info("Built %d grid cells in %.2fs", len(cells), time.perf_counter() - t0)
    return cells