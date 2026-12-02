import imports

def sanitize_filename(name):
    name = name.strip()
    name = imports.re.sub(r'[\\/*?:"<>|]', "_", name)
    name = imports.re.sub(r"\s+", "_", name)
    return name

def save_results(grid, buildings, edges, config):
    """
    Save results based on config.
    
    Args:
        grid (gpd.GeoDataFrame): Grid.
        buildings (gpd.GeoDataFrame): Buildings.
        edges (gpd.GeoDataFrame): Edges.
        config (dict): Configuration.
    """
    folder = config['output_folder']
    imports.os.makedirs(folder, exist_ok=True)
    
    if config.get("place"):
        city_prefix = sanitize_filename(config["place"].split(",")[0])
    else:
        bbox = config["bbox"]
        city_prefix = f"{bbox['north']}_{bbox['south']}_{bbox['east']}_{bbox['west']}"

    if config["save_geojson"]:
        grid.to_file(f"{folder}/{city_prefix}_analysis_grid.geojson", driver="GeoJSON")
        buildings.to_file(f"{folder}/{city_prefix}_buildings.geojson", driver="GeoJSON")
        edges.to_file(f"{folder}/{city_prefix}_edges.geojson", driver="GeoJSON")

    if config["save_csv"]:
        grid.drop(columns="geometry").to_csv(f"{folder}/{city_prefix}_analysis_grid.csv", index=False)