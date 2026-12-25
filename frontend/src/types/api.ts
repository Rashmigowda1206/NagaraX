export type OperatingMode = 'HISTORICAL' | 'LIVE' | 'SIMULATION';

export type PageId =
  | 'overview'
  | 'map'
  | 'density'
  | 'congestion'
  | 'hotspots'
  | 'peak-hours'
  | 'violations'
  | 'road-network'
  | 'predictions'
  | 'incidents'
  | 'reports'
  | 'datasets'
  | 'data-sources'
  | 'models'
  | 'settings'
  | 'users';

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: string;
  permissions?: Record<string, boolean>;
}

export interface SearchLocationResult {
  type: 'location' | 'road';
  id: string;
  road_id?: number;
  name: string;
  subtitle: string;
  lat: number;
  lon: number;
  zoom: number;
  zone_type?: string;
}

export interface CorridorSummary {
  road_name: string;
  area_name: string;
  traffic_volume: number;
  average_speed: number;
  congestion_level: number;
  travel_time_index?: number;
  road_capacity_utilization?: number;
  incident_reports?: number;
  lat: number;
  lon: number;
  observation_count?: number;
  congestion_category: string;
  data_mode: string;
  source: string;
}

export interface AlarmItem {
  id: number;
  event_type: string;
  title: string;
  location: string;
  area_name: string;
  severity: string;
  source: string;
  status: string;
  data_mode: string;
  is_historical: boolean;
  lat?: number;
  lon?: number;
  occurred_at?: string;
  notes?: string;
}

export interface DashboardResponse {
  mode: OperatingMode;
  is_simulated: boolean;
  banner: string;
  city: string;
  city_general_index: {
    index_value: number | null;
    overall_condition: string;
    formula: string;
  };
  kpis: {
    congestion_percentage: number | null;
    average_speed_kph: number | null;
    traffic_volume: number | null;
    cumulative_volume?: number;
    monitored_locations: number;
    active_incidents: number;
    recorded_accidents: number;
    traffic_violations: number;
    high_congestion_locations: number;
    traffic_signal_locations: number;
    osm_roads_count?: number;
    osm_intersections_count?: number;
    data_source_health?: string;
  };
  corridors: CorridorSummary[];
  alarms: AlarmItem[];
  trends: {
    monthly?: Array<{ label: string; volume: number; congestion: number; speed: number; incidents: number }>;
    daily?: Array<{ label: string; volume: number; congestion: number; speed: number }>;
    daily_recent?: Array<{ label: string; volume: number; congestion: number; speed: number; incidents: number }>;
    granularity_note: string;
  };
  weather?: {
    temperature_c?: number | null;
    weather_label?: string;
    wind_speed_kmh?: number | null;
    precipitation_mm?: number | null;
    observed_at?: string | null;
  };
  data_period: {
    start: string | null;
    end: string | null;
    record_count: number;
  };
  live_provider_status?: any;
}

export interface SelectedMapObject {
  kind: 'road' | 'monitoring' | 'signal' | 'hotspot' | 'incident' | 'intersection';
  title: string;
  subtitle?: string;
  lat: number;
  lon: number;
  properties: Record<string, any>;
}
