import requests

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import RouteRequestSerializer
from .utils import (
    find_candidate_stations,
    geocode_address,
    get_route_data,
    select_fuel_stops,
)


class RouteView(APIView):
    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        start = serializer.validated_data["start"]
        finish = serializer.validated_data["finish"]
        mpg = serializer.validated_data["mpg"]
        max_range = serializer.validated_data["max_range"]

        try:
            start_lat, start_lon = geocode_address(start)
            finish_lat, finish_lon = geocode_address(finish)
            route_data = get_route_data(start_lat, start_lon, finish_lat, finish_lon)
            candidates = find_candidate_stations(route_data["geometry"])
            if not candidates:
                return Response(
                    {
                        "detail": "No fuel stations were found near the route. Please verify the input locations or update the fuel price dataset."
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )
            stops, total_cost, total_gallons = select_fuel_stops(
                route_data["distance_miles"], candidates, mpg=mpg, max_range=max_range
            )

            route_geometry = [
                {"latitude": point[1], "longitude": point[0]}
                for point in route_data["geometry"]
            ]
            map_url = (
                "https://www.openstreetmap.org/directions?engine=osrm_car&route="
                f"{start_lat},{start_lon};{finish_lat},{finish_lon}"
            )

            return Response(
                {
                    "start": start,
                    "finish": finish,
                    "route_distance_miles": round(route_data["distance_miles"], 2),
                    "route_duration_seconds": int(route_data["duration_seconds"]),
                    "route_map_url": map_url,
                    "route_geometry": route_geometry,
                    "fuel_stops": [
                        {
                            "name": stop["name"],
                            "address": stop["address"],
                            "city": stop["city"],
                            "state": stop["state"],
                            "latitude": stop["latitude"],
                            "longitude": stop["longitude"],
                            "price": stop["price"],
                            "route_mile": round(stop["route_mile"], 2),
                            "corridor_miles": round(stop["corridor_miles"], 2),
                        }
                        for stop in stops
                    ],
                    "total_fuel_gallons": total_gallons,
                    "total_cost_usd": total_cost,
                }
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except requests.RequestException as exc:
            return Response(
                {"detail": f"External routing service failure: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception as exc:
            return Response(
                {"detail": f"Unexpected error: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
