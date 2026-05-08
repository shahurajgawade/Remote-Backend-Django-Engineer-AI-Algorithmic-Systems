# Route Fuel Optimization API

This Django API returns an optimized route and fuel stops for U.S. trips.

## Features
- Geocodes US addresses using Nominatim (OpenStreetMap)
- Routes using OSRM public API
- Selects fuel stops based on price and distance constraints
- Supports up to 500-mile range and 10 mpg by default
- Returns route geometry, map URL, stops, total fuel, and total cost

## Setup
1. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
2. Run migrations:
   ```bash
   python manage.py migrate
   ```
3. Start the server:
   ```bash
   python manage.py runserver
   ```

## API
POST `/api/route/`

Request JSON:
```json
{
  "start": "New York, NY",
  "finish": "Chicago, IL",
  "mpg": 10,
  "max_range": 500
}
```

Response JSON includes:
- `route_map_url`
- `route_distance_miles`
- `fuel_stops`
- `total_cost_usd`
- `total_fuel_gallons`

## Notes
- Uses `fuel_prices.csv` for fuel price data.
- Map/routing API is OSRM (`router.project-osrm.org`).
- Geocoding API is Nominatim (`nominatim.openstreetmap.org`).
