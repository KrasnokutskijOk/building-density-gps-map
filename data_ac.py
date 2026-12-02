from dataclasses import dataclass, asdict

import imports


@dataclass
class OSMLayerConfig:
    buildings: bool = True
    street_network: bool = True
    accessibility: bool = True

    def enabled_layers(self):
        return {k: v for k, v in asdict(self).items() if v}

    def is_empty(self):
        return not any(asdict(self).values())


def prompt_yes_no(message, default=True):
    default_choice = "Y/n" if default else "y/N"
    while True:
        answer = input(f"{message} [{default_choice}]: ").strip().lower()
        if answer == "":
            return default
        if answer in {"y", "yes"}:
            return True
        if answer in {"n", "no"}:
            return False
        print("Please answer 'y' or 'n'.")


def prompt_osm_layer_selection(default_config=None):
    """Ask the user which OSM download layers should be enabled."""
    if default_config is None:
        default_config = OSMLayerConfig()

    print("Select which OSM layers to download for this analysis:")
    buildings = prompt_yes_no("Download buildings?", default=default_config.buildings)
    street_network = prompt_yes_no("Download street network / roads?", default=default_config.street_network)
    accessibility = prompt_yes_no("Download accessibility features?", default=default_config.accessibility)

    layer_config = OSMLayerConfig(
        buildings=buildings,
        street_network=street_network,
        accessibility=accessibility,
    )

    if layer_config.is_empty():
        raise ValueError("At least one OSM layer must be enabled to run the analysis.")

    return layer_config


def get_area_polygon(place=None, bbox=None, buffer_m=0):
    """
    Get the polygon for the analysis area.
    
    Args:
        place (str): City name.
        bbox (dict): Bounding box dict.
        buffer_m (int): Buffer in meters.
    
    Returns:
        shapely.geometry.Polygon: Area polygon.
    """
    if place:
        gdf = imports.ox.geocode_to_gdf(place)
        polygon = gdf.geometry.iloc[0]
    elif bbox:
        polygon = imports.box(bbox["west"], bbox["south"], bbox["east"], bbox["north"])
    else:
        raise ValueError("Provide place or bbox")
    
    gdf = imports.gpd.GeoDataFrame(geometry=[polygon], crs="EPSG:4326")
    if buffer_m != 0:
        utm = gdf.estimate_utm_crs()
        gdf = gdf.to_crs(utm)
        gdf["geometry"] = gdf.buffer(buffer_m)
        gdf = gdf.to_crs("EPSG:4326")
    return gdf.geometry.iloc[0]

def download_osm_data(area_polygon, layer_config=None, max_area_km2=500):
    """
    Download selected OSM datasets based on user configuration.
    
    Args:
        area_polygon: Area polygon.
        layer_config (OSMLayerConfig, dict, or bool): OSM layer selection; bool is treated as legacy accessibility_enabled.
        max_area_km2 (int): Max area before warning.
    
    Returns:
        tuple: (buildings_gdf or None, nodes_gdf or None, edges_gdf or None, accessibility_gdf or None)
    """
    if layer_config is None:
        layer_config = OSMLayerConfig()
    elif isinstance(layer_config, bool):
        layer_config = OSMLayerConfig(accessibility=layer_config)
    elif isinstance(layer_config, dict):
        layer_config = OSMLayerConfig(**layer_config)

    if layer_config.is_empty():
        raise ValueError("At least one OSM layer must be enabled to download data.")

    area_gdf = imports.gpd.GeoDataFrame(geometry=[area_polygon], crs="EPSG:4326")
    area_km2 = area_gdf.to_crs(area_gdf.estimate_utm_crs()).area.sum() / 1e6
    if area_km2 > max_area_km2:
        imports.warnings.warn(
            f"Area is {area_km2:.1f} km², which may cause memory issues. Consider smaller bbox."
        )

    imports.ox.settings.overpass_timeout = 900
    imports.ox.settings.requests_timeout = 900
    imports.ox.settings.overpass_memory = "2G"
    imports.ox.settings.use_cache = True

    buildings = _download_buildings(area_polygon) if layer_config.buildings else None
    nodes = edges = None
    if layer_config.street_network:
        nodes, edges = _download_street_network(area_polygon)

    accessibility = _download_accessibility_features(area_polygon) if layer_config.accessibility else None

    return buildings, nodes, edges, accessibility


def _download_buildings(area_polygon):
    imports.logging.info("Downloading buildings...")
    return imports.ox.features_from_polygon(area_polygon, tags={"building": True})


def _download_street_network(area_polygon):
    imports.logging.info("Downloading street network...")
    graph = imports.ox.graph_from_polygon(area_polygon, network_type="walk")
    return imports.ox.graph_to_gdfs(graph)


def _download_accessibility_features(area_polygon):
    imports.logging.info("Downloading accessibility features...")
    return imports.ox.features_from_polygon(
        area_polygon,
        tags={"highway": ["crossing", "traffic_signals"], "wheelchair": True}
    )


if __name__ == "__main__":
    print("OSM download layer selector")
    config = prompt_osm_layer_selection()
    print("Selected layers:", config.enabled_layers())