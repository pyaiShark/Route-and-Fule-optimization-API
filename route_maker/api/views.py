from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
import requests

from .utils import get_coords, is_point_in_usa, get_optimal_fuel_stops

class RouteAPIView(APIView):
    def post(self, request):
        origin = request.data.get("origin")
        dest = request.data.get("destination")

        o_lat, o_lng = get_coords(origin)
        d_lat, d_lng = get_coords(dest)
        if None in (o_lat, o_lng, d_lat, d_lng):
            return Response({"error": "Could not geocode locations"}, status=400)

        # Validate in USA
        if not (is_point_in_usa(o_lat, o_lng) and is_point_in_usa(d_lat, d_lng)):
            return Response({"error": "Both points must be inside the USA"}, status=400)

        # Call a routing API (example using OSRM public demo)
        coords = f"{o_lng},{o_lat};{d_lng},{d_lat}"
        osrm_url = f"http://router.project-osrm.org/route/v1/driving/{coords}?overview=full&geometries=geojson"
        
        r = requests.get(osrm_url)
        if r.status_code != 200:
            return Response({"error": "Routing failed"}, status=502)
        route = r.json()["routes"][0]
        
        fuel_stops, total_cost = get_optimal_fuel_stops(route["geometry"]["coordinates"], route["distance"])
        
        return Response({
            "distance_m": route["distance"],
            "duration_s": route["duration"],
            "geometry": route["geometry"],
            "fuel_stops": fuel_stops,
            "total_fuel_cost": total_cost
        }, status=status.HTTP_200_OK)
