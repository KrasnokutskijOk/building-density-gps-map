import imports

def assign_zones(grid):
    """
    Assign zones based on Building Coverage Ratio (BCR).

    Args:
        grid (gpd.GeoDataFrame): Grid with scores.

    Returns:
        gpd.GeoDataFrame: Grid with zones.
    """
    grid["cell_area"] = grid.geometry.area
    grid["building_coverage"] = (
        grid["building_area"] / grid["cell_area"].replace(0, imports.np.nan)
    ).fillna(0).clip(0, 1)

    def classify(coverage):
        if coverage < 0.25:
            return "green"
        if coverage < 0.45:
            return "yellow"
        return "red"

    grid["zone"] = grid["building_coverage"].apply(classify)
    return grid