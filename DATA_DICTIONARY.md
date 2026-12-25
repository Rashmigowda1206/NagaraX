# Data Dictionary – TrafficIQ

## Primary Dataset Fields (`Banglore_traffic_Dataset.csv` -> `traffic_observations`)
| Source Column | DB Column | Unit / Range | Validation Rule |
|---|---|---|---|
| `Date` | `observed_date` | `YYYY-MM-DD` (daily) | Parsed strictly to ISO `date`; unparseable rows quarantined |
| `Area Name` | `area_name` | Bengaluru locality string | Trimmed; `"M.G. Road"` normalized to `"MG Road"` |
| `Road/Intersection Name` | `road_name` | Bengaluru road/junction | Matched against verified OSM/Nominatim locations |
| `Traffic Volume` | `traffic_volume` | Vehicles / day (int >= 0) | Numeric >= 0 |
| `Average Speed` | `average_speed` | km/h (`0 < speed <= 140`) | Outliers > 140 or <= 0 quarantined |
| `Travel Time Index` | `travel_time_index` | Ratio (>= 1.0 typical) | Numeric float |
| `Congestion Level` | `congestion_level` | Percentage `0–100` | Numeric `0 <= c <= 100` |
| `Road Capacity Utilization` | `road_capacity_utilization` | Percentage `0–100` | Numeric float |
| `Incident Reports` | `incident_reports` | Count (int >= 0) | Numeric int |
| `Environmental Impact` | `environmental_impact` | Score | Numeric float |
| `Public Transport Usage` | `public_transport_usage` | Score / % | Numeric float |
| `Traffic Signal Compliance` | `traffic_signal_compliance` | Percentage `0–100` | Numeric float |
| `Parking Usage` | `parking_usage` | Percentage `0–100` | Numeric float |
| `Pedestrian and Cyclist Count` | `pedestrian_cyclist_count` | Count (int >= 0) | Numeric int |
| `Weather Conditions` | `weather_conditions` | Clear, Overcast, Fog, Rain, Windy | String |
| `Roadwork and Construction Activity` | `roadwork_activity` | Boolean (`Yes`/`No` -> bool) | Normalized boolean |

## Derived Analytical Indicators
- **Congestion Category (`congestion_category`)**:
  - `GREEN` (Smooth): `< 35%` (configurable)
  - `YELLOW` (Moderate): `35% – 64.9%`
  - `ORANGE` (Heavy): `65% – 84.9%`
  - `RED` (Severe): `>= 85%`
- **Bengaluru Traffic Index (City General Index, 0–100 flow health)**:
  `0.70 * (100 - (0.45*Congestion + 0.30*CapacityUtil + 0.25*min(100, (TTI-1)*100))) + 0.30 * min(100, (AvgSpeed/60)*100)`
- **Traffic Density Score (`traffic_density_score`)**:
  `0.60 * (Volume / MaxVolume * 100) + 0.40 * CapacityUtilization`
