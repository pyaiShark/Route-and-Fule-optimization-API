from shapely.geometry import Point, shape, LineString
from shapely.ops import unary_union
from geopy.geocoders import Nominatim
import geopandas as gpd
import pandas as pd
from pyproj import Transformer
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEOJSON_PATH = os.path.join(BASE_DIR, "utils", "usa_polygon.geojson")

with open(GEOJSON_PATH, encoding="utf-8") as f:
    USA_GEO = []
    for data in json.load(f)["features"]:
        USA_GEO.append(data["geometry"])
    
    USA_POLY = unary_union([shape(geom) for geom in USA_GEO])

geolocator = Nominatim(user_agent="myapp")

def geocode_address(addr):
    loc = geolocator.geocode(addr, exactly_one=True)
    if not loc:
        return None
    return {"lat": loc.latitude, "lng": loc.longitude, "raw": loc.raw}

def is_point_in_usa(lat, lng):
    return USA_POLY.contains(Point(lng, lat))  # shapely uses (x,y) == (lng,lat)

# Accept either strings or dicts
def get_coords(val):
    '''
    input format:
    {
    "origin": {
        "lat": 40.7127281,
        "lng": -74.0060152
    },
    "destination": {
        "lat": 40.7352974,
        "lng": -74.0038389
    }}
    '''
    if isinstance(val, dict) and "lat" in val and "lng" in val:
        return val["lat"], val["lng"]
    if isinstance(val, str):
        g = geocode_address(val)
        return (g["lat"], g["lng"]) if g else (None, None)
    return (None, None)


FUEL_GDF = None
FUEL_GDF_PROJ = None

def get_fuel_gdf():
    global FUEL_GDF
    if FUEL_GDF is not None:
        return FUEL_GDF
        
    # The geocoded CSV is saved in the project root by test_geocoding.py
    csv_path = os.path.join(BASE_DIR, "..", "..", "fuel_prices_geocoded_final.csv")
    if not os.path.exists(csv_path):
        print(f"File not found: {csv_path}")
        return None
        
    try:
        df = pd.read_csv(csv_path)
        df = df.dropna(subset=['lat', 'lng', 'Retail Price'])
        
        gdf = gpd.GeoDataFrame(
            df,
            geometry=gpd.points_from_xy(df['lng'], df['lat']),
            crs='EPSG:4326'
        )
        FUEL_GDF = gdf
        return gdf
    except Exception as e:
        print("Error loading fuel data:", e)
        return None

def get_fuel_gdf_proj():
    global FUEL_GDF_PROJ
    if FUEL_GDF_PROJ is not None:
        return FUEL_GDF_PROJ
        
    gdf = get_fuel_gdf()
    if gdf is not None and not gdf.empty:
        # Pre-project and cache to EPSG:3857 for faster routing queries
        FUEL_GDF_PROJ = gdf.to_crs('EPSG:3857')
        # Ensure the spatial index is built
        _ = FUEL_GDF_PROJ.sindex
        return FUEL_GDF_PROJ
    return None

def get_optimal_fuel_stops(route_coords, total_distance_meters):
    """
    route_coords: list of [lng, lat]
    total_distance_meters: float
    Returns (stops_list, total_cost)
    """
    gdf_proj = get_fuel_gdf_proj()
    if gdf_proj is None or gdf_proj.empty:
        return [], 0.0
        
    # Project route to 3857
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    route_coords_proj = [transformer.transform(c[0], c[1]) for c in route_coords]
    route_line_proj = LineString(route_coords_proj)
    
    # Buffer the route by ~16000 meters (10 miles) to find nearby gas stations
    route_buffer = route_line_proj.buffer(16000)
    
    # Use bounding box to filter stations efficiently before using precise .within
    xmin, ymin, xmax, ymax = route_buffer.bounds
    possible_matches = gdf_proj.cx[xmin:xmax, ymin:ymax]
    nearby_stations = possible_matches[possible_matches.geometry.within(route_buffer)].copy()
    
    if nearby_stations.empty:
        return [], 0.0
        
    # Calculate each station's distance along the route (1D distance from start)
    # project() returns the distance along the line
    nearby_stations['route_dist_meters'] = nearby_stations.geometry.apply(lambda geom: route_line_proj.project(geom))
    
    # Convert distances to miles
    nearby_stations['route_dist_miles'] = nearby_stations['route_dist_meters'] * 0.000621371
    total_route_dist_miles = total_distance_meters * 0.000621371
    
    # Sort stations by distance along the route
    stations = nearby_stations.sort_values('route_dist_miles').to_dict('records')
    
    max_range_miles = 500.0
    current_dist = 0.0
    stops = []
    total_cost = 0.0
    
    while total_route_dist_miles - current_dist > max_range_miles:
        # Find all reachable stations from current_dist
        reachable = [s for s in stations if current_dist < s['route_dist_miles'] <= current_dist + max_range_miles]
        
        if not reachable:
            # If no stations are strictly within 500 miles, relax the constraint to find the closest one ahead
            ahead = [s for s in stations if s['route_dist_miles'] > current_dist]
            if not ahead:
                break # Can't reach destination
            # Pick the very next station to avoid stranding
            best_station = ahead[0]
        else:
            # Pick the cheapest station in range
            best_station = min(reachable, key=lambda x: x['Retail Price'])
            
        stops.append(best_station)
        
        # Calculate cost for this leg
        dist_driven = best_station['route_dist_miles'] - current_dist
        gallons_needed = dist_driven / 10.0
        
        cost = gallons_needed * best_station['Retail Price']
        total_cost += cost
        
        current_dist = best_station['route_dist_miles']
        
    # Final leg to destination
    dist_driven = total_route_dist_miles - current_dist
    gallons_needed = dist_driven / 10.0
    if stops:
        total_cost += gallons_needed * stops[-1]['Retail Price']
    else:
        # If trip is < 500 miles, no stops needed, but we must calculate cost.
        # Pick the cheapest station overall on the route to fill up
        if stations:
            best_station = min(stations, key=lambda x: x['Retail Price'])
            total_cost += gallons_needed * best_station['Retail Price']
            stops.append(best_station)
            
    # Format stops for API response
    formatted_stops = []
    for s in stops:
        formatted_stops.append({
            "name": s.get("Truckstop Name", "Unknown Station"),
            "city": s.get("City", ""),
            "state": s.get("State", ""),
            "price": s["Retail Price"],
            "lat": s["lat"],
            "lng": s["lng"],
            "route_dist_miles": round(s["route_dist_miles"], 1)
        })
        
    return formatted_stops, round(total_cost, 2)
