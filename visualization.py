import imports

def create_map(grid, output_html="output/map.html", max_cells=50000, city_prefix="city"):
    """
    Create an optimized Folium map. Limit cells for performance.
    
    Args:
        grid (gpd.GeoDataFrame): Grid.
        output_html (str): Output path.
        max_cells (int): Max cells to display.
        city_prefix (str): City prefix for output file naming.
    
    Returns:
        folium.Map: The map.
    """
    grid = grid.to_crs("EPSG:4326")
    if len(grid) > max_cells:
        imports.logging.warning(f"Grid has {len(grid)} cells; sampling to {max_cells} for map performance.")
        grid = grid.sample(max_cells)

    if grid.empty or grid.geometry.is_empty.all():
        imports.logging.warning("Grid is empty or invalid; creating fallback map at (0,0).")
        center_lat, center_lon = 0, 0
    else:
        center = grid.geometry.unary_union.centroid
        center_lat, center_lon = center.y, center.x

    m = imports.folium.Map(location=[center_lat, center_lon], zoom_start=13, tiles="cartodbpositron")

    style_map = {
        "green": {"fillColor": "green", "color": "black", "weight": 1, "fillOpacity": 0.6},
        "yellow": {"fillColor": "yellow", "color": "black", "weight": 1, "fillOpacity": 0.6},
        "red": {"fillColor": "red", "color": "black", "weight": 1, "fillOpacity": 0.6},
        "unknown": {"fillColor": "gray", "color": "black", "weight": 1, "fillOpacity": 0.4},
    }

    if "zone" not in grid.columns:
        imports.logging.warning("Grid missing 'zone'; rendering all cells with fallback styling.")
        grid = grid.copy()
        grid["zone"] = "unknown"

    tooltip_fields = ["cell_id", "building_coverage", "cell_area", "building_area", "zone"]

    for zone, style in style_map.items():
        subset = grid[grid["zone"] == zone].copy()
        if subset.empty:
            continue
        for field in tooltip_fields:
            if field not in subset.columns:
                subset[field] = None

        imports.folium.GeoJson(
            subset.to_json(),
            style_function=lambda feature, s=style: s,
            tooltip=imports.folium.GeoJsonTooltip(fields=tooltip_fields)
        ).add_to(m)

    output_dir = imports.os.path.dirname(output_html)
    if output_dir:
        imports.os.makedirs(output_dir, exist_ok=True)
    m.save(output_html.replace("map.html", f"{city_prefix}_map.html"))
    return m