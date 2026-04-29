# Route Optimization API Backend

This is the backend for the Route Optimization API, built with Django. The application calculates paths between locations in the United States and identifies the most cost-effective fuel stops within a 500-mile vehicle range.

## Features

- **Geocoding:** Converts starting and ending locations (addresses/city names) into standard GPS coordinates using Geopy (Nominatim).
- **Bounds Validation:** Validates that the requested route falls within the United States using geographical boundaries.
- **Routing:** Integrates with the OSRM (Open Source Routing Machine) API to generate driving routes and extract path geometry.
- **Spatial Analysis:** Utilizes GeoPandas and Shapely to create a 10-mile spatial buffer along the route to identify nearby fuel stations.
- **Cost Optimization:** Implements a Greedy algorithm to calculate the cheapest gas stops without exceeding the vehicle's 500-mile range threshold.
- **Fuel Cost Calculation:** Returns the list of chosen stops, coordinates, total distance, and overall fuel cost (assuming 10 MPG fuel efficiency).

## Tech Stack

- **Framework:** Django, Django REST Framework (DRF)
- **Geospatial Processing:** GeoPandas, Shapely, Pandas
- **External APIs:** OSRM (Routing), Geopy/Nominatim (Geocoding)

## Project Architecture & Logic

The API processes routing requests in the following order:
1. **Data Ingestion:** Loads `fuel_prices_geocoded_final.csv.csv` containing USA gas station locations and prices, cleaning and converting the data into a GeoDataFrame.
2. **Input Validation:** Confirms that start/end coordinates are valid and within US borders.
3. **OSRM Routing:** Fetches the driving route as a line string geometry.
4. **Spatial Buffering & Filtering:** Transforms the coordinate reference system (to EPSG:3857) to accurately project a 10-mile search radius around the entire route. Points outside this buffer are filtered out.
5. **Greedy Optimization:** Sorts gas stations by route distance. A greedy algorithm loops through the available stations, finding the cheapest stop within each 500-mile interval.
6. **Result Generation:** Calculates the total cost based on distance driven between selected stops and constructs the final JSON response.

## Setup and Installation

### Prerequisites
- Python 3.8+
- [uv](https://github.com/astral-sh/uv) (Extremely fast Python package installer and resolver)

### Installation Steps

1. **Navigate to the Backend Directory:**
   ```bash
   cd Backend
   ```

2. **Set up a Virtual Environment with uv:**
   ```bash
   uv venv
   # Windows
   .venv\Scripts\activate
   # macOS/Linux
   source .venv/bin/activate
   ```

3. **Install Dependencies:**
   Install the required packages using uv.
   ```bash
   uv pip install -r requirements.txt
   ```

4. **Prepare the Data:**
   Ensure `fuel_prices_geocoded.csv` and `usa_polygon.geojson` are located in their appropriate directories as expected by the application.

5. **Run Migrations (if applicable):**
   ```bash
   cd route_maker
   python manage.py migrate
   ```

6. **Start the Development Server:**
   ```bash
   python manage.py runserver
   ```
   The backend will start locally at `http://127.0.0.1:8000/`.

## API Documentation

### Calculate Route and Fuel Stops
**Endpoint:** `/api/route/` (or similar depending on `urls.py`)
**Method:** `POST` / `GET` (Depending on implementation)

**Description:** Accepts start and finish points, and returns the optimized route along with the cheapest fuel stops.

**Example Response:**
```json
{
  "total_cost": 150.75,
  "fuel_stops": [
    {
      "station_name": "Example Gas Station",
      "coordinates": [34.0522, -118.2437],
      "price": 3.45,
      "mile_marker": 350.5
    }
  ],
  "map_html": "<iframe src=...>"
}
```

## Contributing
- To make modifications to the route optimization logic, refer to the spatial logic implementations located within `map_route/utils`.
- Add unit tests for any new spatial queries or algorithm changes.
