import imports


def get_user_inputs():
    """
    Collect user inputs for the analysis. Designed for CLI/Jupyter; extend with ipywidgets for Colab.
    
    Returns:
        dict: Configuration dictionary with user choices.
    """
    config = imports.DEFAULT_CONFIG.copy()
    
    print("=== OSM City Analysis Pipeline ===")
    print("Enter parameters (press Enter for defaults):")
    
    # City or bbox
    place = input("City name (e.g., 'Vienna, Austria') or leave blank for bbox: ").strip()
    if not place:
        try:
            north = float(input("North latitude: "))
            south = float(input("South latitude: "))
            east = float(input("East longitude: "))
            west = float(input("West longitude: "))
            bbox = {'north': north, 'south': south, 'east': east, 'west': west}
        except ValueError:
            raise ValueError("Invalid bbox coordinates.")
    else:
        bbox = None
    
    # Other params
    config['cell_size_m'] = int(input(f"Grid cell size in meters (default {config['cell_size_m']}): ") or config['cell_size_m'])
    config['accessibility_enabled'] = input("Enable accessibility analysis? (y/n, default y): ").strip().lower() in ('y', 'yes', '')
    config['output_folder'] = input(f"Output folder (default {config['output_folder']}): ").strip() or config['output_folder']
    config['save_csv'] = input("Save CSV? (y/n, default y): ").strip().lower() in ('y', 'yes', '')
    config['save_geojson'] = input("Save GeoJSON? (y/n, default y): ").strip().lower() in ('y', 'yes', '')
    config['save_html'] = input("Save HTML map? (y/n, default y): ").strip().lower() in ('y', 'yes', '')
    
    return {'place': place, 'bbox': bbox, **config}

def validate_inputs(config):
    """
    Basic validation for inputs.
    
    Args:
        config (dict): Configuration dictionary.
    
    Raises:
        ValueError: If inputs are invalid.
    """
    if not config.get('place') and not config.get('bbox'):
        raise ValueError("Must provide either place or bbox.")
    if config['cell_size_m'] <= 0:
        raise ValueError("Cell size must be positive.")