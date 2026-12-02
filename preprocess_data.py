import imports

def preprocess_data(buildings, edges, accessibility, grid_crs):
    """
    Preprocess data: Convert CRS, clip to grid bounds if needed for efficiency.
    
    Args:
        buildings (gpd.GeoDataFrame): Buildings.
        edges (gpd.GeoDataFrame): Edges.
        accessibility (gpd.GeoDataFrame or None): Accessibility.
        grid_crs: Target CRS.
    
    Returns:
        tuple: Processed GeoDataFrames.
    """
    buildings = buildings.to_crs(grid_crs)
    edges = edges.to_crs(grid_crs)
    if accessibility is not None:
        accessibility = accessibility.to_crs(grid_crs)
    return buildings, edges, accessibility