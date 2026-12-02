import os
import logging
import osmnx as ox
import geopandas as gpd
import pandas as pd
import numpy as np
import folium
from shapely.geometry import box
from shapely.ops import unary_union
import warnings
import re

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


ox.settings.use_cache = True
ox.settings.log_console = False
ox.settings.timeout = 900
ox.settings.requests_timeout = 900
ox.settings.overpass_memory = "2G"


DEFAULT_CONFIG = {
    'cell_size_m': 250,
    'buffer_m': 200,
    'accessibility_enabled': True,
    'save_csv': True,
    'save_geojson': True,
    'save_html': True,
    'output_folder': 'output',
    'max_area_km2': 500,  # Warn if area exceeds this for memory issues
}