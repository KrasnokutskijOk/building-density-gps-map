import imports
from ui import get_user_inputs, validate_inputs
import data_ac
import metric_calc
import zoning
import grid_building
import saving
import visualization


def _safe_empty_gdf(crs="EPSG:4326"):
    return imports.gpd.GeoDataFrame(geometry=[], crs=crs)


def _normalize_osm_layer_config(config):
    if isinstance(config.get("download_layers"), dict):
        layers = config["download_layers"]
        return data_ac.OSMLayerConfig(
            buildings=layers.get("buildings", True),
            street_network=layers.get("street_network", True),
            accessibility=layers.get("accessibility", True),
        )

    return data_ac.OSMLayerConfig(
        buildings=config.get("buildings", config.get("download_buildings", True)),
        street_network=config.get(
            "street_network",
            config.get("download_street_network", config.get("roads_enabled", True)),
        ),
        accessibility=config.get("accessibility", config.get("accessibility_enabled", True)),
    )


def run_analysis(config):
    """
    Main pipeline execution.
    
    Args:
        config (dict): Configuration dictionary.
    
    Returns:
        dict: Results.
    """
    try:
        area_polygon = data_ac.get_area_polygon(
            place=config.get('place'),
            bbox=config.get('bbox'),
            buffer_m=config['buffer_m']
        )
        
        layer_config = _normalize_osm_layer_config(config)
        imports.logging.info("Selected OSM download layers: %s", layer_config.enabled_layers())
        buildings, nodes, edges, accessibility = data_ac.download_osm_data(
            area_polygon, layer_config, config['max_area_km2']
        )

        buildings = buildings if buildings is not None else _safe_empty_gdf()
        nodes = nodes if nodes is not None else _safe_empty_gdf()
        edges = edges if edges is not None else _safe_empty_gdf()
        accessibility = accessibility if accessibility is not None else _safe_empty_gdf()

        grid = grid_building.build_grid(area_polygon, config['cell_size_m'])
        
        grid = metric_calc.calculate_scores(grid, buildings, edges, accessibility)
        
        grid = zoning.assign_zones(grid)
        
        result = {
            "grid": grid,
            "buildings": buildings,
            "nodes": nodes,
            "edges": edges,
            "accessibility": accessibility,
        }
        
        saving.save_results(grid, buildings, edges, config)
        
        if config['save_html']:
            visualization.create_map(grid, f"{config['output_folder']}/map.html")
        
        imports.logging.info("Analysis complete.")
        return result
    
    except Exception as e:
        imports.logging.error(f"Error in analysis: {e}")
        raise

if __name__ == "__main__":
    config = get_user_inputs()
    validate_inputs(config)
    result = run_analysis(config)