import { useEffect, useMemo, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import {
  Activity,
  AlertTriangle,
  Compass,
  Crosshair,
  Flame,
  Layers,
  MapPin,
  Radio,
  Search,
  ShieldAlert,
  TrafficCone,
  X,
} from 'lucide-react';
import { apiFetch } from '../lib/api';
import type {
  DashboardResponse,
  OperatingMode,
  SearchLocationResult,
  SelectedMapObject,
} from '../types/api';

interface BengaluruMapProps {
  mode: OperatingMode;
  dashboard: DashboardResponse | null;
  selectedObject: SelectedMapObject | null;
  onSelectObject: (obj: SelectedMapObject | null) => void;
  focusTarget: { lat: number; lon: number; zoom?: number; label?: string } | null;
  fullHeight?: boolean;
}

const DEFAULT_CENTER: [number, number] = [77.5946, 12.9716];
const DEFAULT_ZOOM = 11.2;
const BENGALURU_BOUNDS: [[number, number], [number, number]] = [
  [77.32, 12.70],
  [77.90, 13.26],
];

const LIGHT_MOBILITY_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    'esri-light-base': {
      type: 'raster',
      tiles: [
        'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
      ],
      tileSize: 256,
      attribution: '© OpenStreetMap contributors © Esri Light Gray Canvas',
    },
    'esri-light-ref': {
      type: 'raster',
      tiles: [
        'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}',
      ],
      tileSize: 256,
    },
  },
  layers: [
    {
      id: 'bg',
      type: 'background',
      paint: { 'background-color': '#F0F4F8' },
    },
    {
      id: 'esri-light-base-tiles',
      type: 'raster',
      source: 'esri-light-base',
      paint: {
        'raster-opacity': 0.95,
        'raster-contrast': 0.08,
      },
    },
    {
      id: 'esri-light-ref-tiles',
      type: 'raster',
      source: 'esri-light-ref',
      paint: {
        'raster-opacity': 0.85,
      },
    },
  ],
};

export function BengaluruMap({
  mode,
  dashboard,
  selectedObject,
  onSelectObject,
  focusTarget,
  fullHeight = false,
}: BengaluruMapProps) {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [mapReady, setMapReady] = useState(false);

  const [layersData, setLayersData] = useState<any>(null);
  const [supportedLayers, setSupportedLayers] = useState<Record<string, boolean>>({});
  const [visibleLayers, setVisibleLayers] = useState<Record<string, boolean>>({
    road_network: true,
    traffic_density: true,
    congestion_heatmap: true,
    accident_hotspots: true,
    traffic_signals: true,
    intersections: false,
    traffic_violations: false,
    traffic_incidents: true,
  });

  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchLocationResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [layerDrawerOpen, setLayerDrawerOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    apiFetch(`/api/map/layers?mode=${mode}`)
      .then((res) => {
        if (cancelled) return;
        setLayersData(res.layers);
        setSupportedLayers(res.supported_layers || {});
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [mode]);

  useEffect(() => {
    const q = searchQuery.trim();
    if (!q) {
      setSearchResults([]);
      return;
    }
    const timer = setTimeout(() => {
      setSearching(true);
      apiFetch(`/api/map/search?q=${encodeURIComponent(q)}`)
        .then((res) => setSearchResults(res.results || []))
        .catch(() => setSearchResults([]))
        .finally(() => setSearching(false));
    }, 220);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: LIGHT_MOBILITY_STYLE,
      center: DEFAULT_CENTER,
      zoom: DEFAULT_ZOOM,
      minZoom: 9.8,
      maxZoom: 18,
      maxBounds: BENGALURU_BOUNDS,
      attributionControl: false,
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), 'bottom-right');

    map.on('load', () => {
      const emptyFC = { type: 'FeatureCollection', features: [] };
      map.addSource('osm-roads', { type: 'geojson', data: emptyFC as any });
      map.addSource('monitoring-pts', { type: 'geojson', data: emptyFC as any });
      map.addSource('traffic-signals', {
        type: 'geojson',
        data: emptyFC as any,
        cluster: true,
        clusterMaxZoom: 14,
        clusterRadius: 38,
      });
      map.addSource('intersections', { type: 'geojson', data: emptyFC as any });
      map.addSource('accident-hotspots', { type: 'geojson', data: emptyFC as any });
      map.addSource('traffic-violations', { type: 'geojson', data: emptyFC as any });
      map.addSource('traffic-incidents', { type: 'geojson', data: emptyFC as any });

      // Crisp Mobility Road Casing + Road Line
      map.addLayer({
        id: 'osm-roads-glow',
        type: 'line',
        source: 'osm-roads',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': '#FFFFFF',
          'line-width': ['interpolate', ['linear'], ['zoom'], 10, 3.2, 14, 6.5],
          'line-opacity': 0.7,
        },
      });

      map.addLayer({
        id: 'osm-roads-line',
        type: 'line',
        source: 'osm-roads',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': [
            'match',
            ['get', 'congestion_category'],
            'RED',
            '#EF4444',
            'ORANGE',
            '#F97316',
            'YELLOW',
            '#F59E0B',
            'GREEN',
            '#10B981',
            '#2563EB',
          ],
          'line-width': [
            'match',
            ['get', 'highway_class'],
            'motorway',
            3.4,
            'trunk',
            2.9,
            'primary',
            2.3,
            1.7,
          ],
          'line-opacity': 0.88,
        },
      });

      // Traffic Density / Congestion Heatmap
      map.addLayer({
        id: 'congestion-heatmap-layer',
        type: 'heatmap',
        source: 'monitoring-pts',
        paint: {
          'heatmap-weight': ['interpolate', ['linear'], ['coalesce', ['get', 'congestion_level'], 50], 0, 0.1, 100, 1],
          'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 10, 0.85, 15, 1.6],
          'heatmap-color': [
            'interpolate',
            ['linear'],
            ['heatmap-density'],
            0,
            'rgba(37,99,235,0)',
            0.25,
            'rgba(16,185,129,0.42)',
            0.5,
            'rgba(245,158,11,0.58)',
            0.75,
            'rgba(249,115,22,0.72)',
            1,
            'rgba(239,68,68,0.84)',
          ],
          'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 10, 22, 14, 44],
          'heatmap-opacity': 0.65,
        },
      });

      // Corridor Monitoring Points
      map.addLayer({
        id: 'monitoring-pts-circle',
        type: 'circle',
        source: 'monitoring-pts',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 6, 15, 11],
          'circle-color': [
            'match',
            ['get', 'congestion_category'],
            'RED',
            '#EF4444',
            'ORANGE',
            '#F97316',
            'YELLOW',
            '#F59E0B',
            'GREEN',
            '#10B981',
            '#2563EB',
          ],
          'circle-stroke-width': 2.5,
          'circle-stroke-color': '#FFFFFF',
          'circle-opacity': 0.95,
        },
      });

      // Clustered Traffic Signals (OSM)
      map.addLayer({
        id: 'signals-clusters',
        type: 'circle',
        source: 'traffic-signals',
        filter: ['has', 'point_count'],
        paint: {
          'circle-color': '#FFFFFF',
          'circle-stroke-color': '#2563EB',
          'circle-stroke-width': 2.2,
          'circle-radius': ['step', ['get', 'point_count'], 13, 15, 16, 50, 20],
        },
      });
      map.addLayer({
        id: 'signals-cluster-count',
        type: 'symbol',
        source: 'traffic-signals',
        filter: ['has', 'point_count'],
        layout: {
          'text-field': '{point_count_abbreviated}',
          'text-size': 11,
        },
        paint: { 'text-color': '#2563EB' },
      });
      map.addLayer({
        id: 'signals-unclustered',
        type: 'circle',
        source: 'traffic-signals',
        filter: ['!', ['has', 'point_count']],
        paint: {
          'circle-color': '#0D9488',
          'circle-radius': 4.5,
          'circle-stroke-width': 1.5,
          'circle-stroke-color': '#FFFFFF',
        },
      });

      // Important Intersections
      map.addLayer({
        id: 'intersections-circle',
        type: 'circle',
        source: 'intersections',
        layout: { visibility: 'none' },
        paint: {
          'circle-color': '#3B82F6',
          'circle-radius': 4.5,
          'circle-stroke-width': 1.5,
          'circle-stroke-color': '#FFFFFF',
        },
      });

      // Accident Hotspots
      map.addLayer({
        id: 'hotspots-halo',
        type: 'circle',
        source: 'accident-hotspots',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 14, 15, 26],
          'circle-color': '#EF4444',
          'circle-opacity': 0.2,
          'circle-stroke-color': '#EF4444',
          'circle-stroke-width': 1.5,
        },
      });
      map.addLayer({
        id: 'hotspots-core',
        type: 'circle',
        source: 'accident-hotspots',
        paint: {
          'circle-radius': 6,
          'circle-color': '#EF4444',
          'circle-stroke-color': '#FFFFFF',
          'circle-stroke-width': 2,
        },
      });

      // Traffic Violations
      map.addLayer({
        id: 'violations-circle',
        type: 'circle',
        source: 'traffic-violations',
        layout: { visibility: 'none' },
        paint: {
          'circle-radius': 8.5,
          'circle-color': '#F59E0B',
          'circle-opacity': 0.85,
          'circle-stroke-width': 2,
          'circle-stroke-color': '#FFFFFF',
        },
      });

      // Traffic Incidents / Alarms
      map.addLayer({
        id: 'incidents-circle',
        type: 'circle',
        source: 'traffic-incidents',
        paint: {
          'circle-radius': 6.5,
          'circle-color': '#EF4444',
          'circle-stroke-width': 2,
          'circle-stroke-color': '#FEF3C7',
        },
      });

      // Click handlers
      map.on('click', 'osm-roads-line', (e) => {
        const feat = e.features?.[0];
        if (!feat) return;
        const p = feat.properties || {};
        onSelectObject({
          kind: 'road',
          title: p.name || 'Bengaluru Road',
          subtitle: `OSM ${p.highway_class || 'Road'} • ${p.length_km || 0} km`,
          lat: Number(p.center_lat || e.lngLat.lat),
          lon: Number(p.center_lon || e.lngLat.lng),
          properties: p,
        });
      });

      map.on('click', 'monitoring-pts-circle', (e) => {
        const feat = e.features?.[0];
        if (!feat) return;
        const p = feat.properties || {};
        onSelectObject({
          kind: 'monitoring',
          title: p.road_name || p.area_name,
          subtitle: `${p.area_name} • ${p.data_mode || 'HISTORICAL'}`,
          lat: e.lngLat.lat,
          lon: e.lngLat.lng,
          properties: p,
        });
      });

      map.on('click', 'hotspots-core', (e) => {
        const feat = e.features?.[0];
        if (!feat) return;
        const p = feat.properties || {};
        onSelectObject({
          kind: 'hotspot',
          title: `${p.hotspot_code}: ${p.location_label}`,
          subtitle: p.classification_label || 'HISTORICAL ACCIDENT CONCENTRATION',
          lat: e.lngLat.lat,
          lon: e.lngLat.lng,
          properties: p,
        });
      });

      map.on('click', 'signals-unclustered', (e) => {
        const feat = e.features?.[0];
        if (!feat) return;
        const p = feat.properties || {};
        onSelectObject({
          kind: 'signal',
          title: p.name || 'Traffic Signal',
          subtitle: p.source || 'OpenStreetMap',
          lat: e.lngLat.lat,
          lon: e.lngLat.lng,
          properties: p,
        });
      });

      map.on('click', 'incidents-circle', (e) => {
        const feat = e.features?.[0];
        if (!feat) return;
        const p = feat.properties || {};
        onSelectObject({
          kind: 'incident',
          title: p.title || p.event_type,
          subtitle: `${p.location} • ${p.status}`,
          lat: e.lngLat.lat,
          lon: e.lngLat.lng,
          properties: p,
        });
      });

      for (const lyr of [
        'osm-roads-line',
        'monitoring-pts-circle',
        'hotspots-core',
        'signals-unclustered',
        'incidents-circle',
      ]) {
        map.on('mouseenter', lyr, () => {
          map.getCanvas().style.cursor = 'pointer';
        });
        map.on('mouseleave', lyr, () => {
          map.getCanvas().style.cursor = '';
        });
      }

      setMapReady(true);
    });

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !layersData) return;

    const setSrc = (srcId: string, fc: any) => {
      const src = map.getSource(srcId) as maplibregl.GeoJSONSource | undefined;
      if (src && fc) src.setData(fc);
    };

    setSrc('osm-roads', layersData.road_network);
    setSrc('monitoring-pts', layersData.monitoring_points);
    setSrc('traffic-signals', layersData.traffic_signals);
    setSrc('intersections', layersData.intersections);
    setSrc('accident-hotspots', layersData.accident_hotspots);
    setSrc('traffic-violations', layersData.traffic_violations);
    setSrc('traffic-incidents', layersData.traffic_incidents);
  }, [mapReady, layersData]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const setVis = (layerIds: string[], on: boolean) => {
      for (const id of layerIds) {
        if (map.getLayer(id)) {
          map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
        }
      }
    };
    setVis(['osm-roads-glow', 'osm-roads-line'], !!visibleLayers.road_network);
    setVis(['monitoring-pts-circle'], !!visibleLayers.traffic_density);
    setVis(['congestion-heatmap-layer'], !!visibleLayers.congestion_heatmap);
    setVis(['hotspots-halo', 'hotspots-core'], !!visibleLayers.accident_hotspots);
    setVis(['signals-clusters', 'signals-cluster-count', 'signals-unclustered'], !!visibleLayers.traffic_signals);
    setVis(['intersections-circle'], !!visibleLayers.intersections);
    setVis(['violations-circle'], !!visibleLayers.traffic_violations);
    setVis(['incidents-circle'], !!visibleLayers.traffic_incidents);
  }, [mapReady, visibleLayers]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !focusTarget) return;
    map.flyTo({
      center: [focusTarget.lon, focusTarget.lat],
      zoom: focusTarget.zoom || 14.2,
      duration: 900,
    });
  }, [focusTarget]);

  const handleSelectSearchResult = async (item: SearchLocationResult) => {
    setSearchQuery(item.name);
    setSearchResults([]);
    mapRef.current?.flyTo({
      center: [item.lon, item.lat],
      zoom: item.zoom || 14,
      duration: 900,
    });

    if (item.type === 'road' && item.road_id) {
      try {
        const detail = await apiFetch(`/api/roads/${item.road_id}`);
        onSelectObject({
          kind: 'road',
          title: detail.name,
          subtitle: `OSM ${detail.highway_class} • ${detail.length_km} km`,
          lat: detail.center.lat,
          lon: detail.center.lon,
          properties: detail,
        });
        return;
      } catch {
        // fallback below
      }
    }

    onSelectObject({
      kind: 'monitoring',
      title: item.name,
      subtitle: item.subtitle,
      lat: item.lat,
      lon: item.lon,
      properties: {
        road_name: item.name,
        area_name: item.name,
        source: 'OpenStreetMap Nominatim Verified Location',
        lat: item.lat,
        lon: item.lon,
      },
    });
  };

  const resetBengaluruView = () => {
    mapRef.current?.flyTo({ center: DEFAULT_CENTER, zoom: DEFAULT_ZOOM, duration: 800 });
  };

  const legendEntries = useMemo(
    () => [
      { key: 'traffic_density', label: 'Corridor Monitor', color: '#2563EB', icon: Radio },
      { key: 'traffic_signals', label: 'Traffic Signal (OSM)', color: '#0D9488', icon: TrafficCone },
      { key: 'accident_hotspots', label: 'Accident Hotspot', color: '#EF4444', icon: Flame },
      { key: 'road_network', label: 'Congestion Roads', color: '#F97316', icon: AlertTriangle },
      { key: 'congestion_heatmap', label: 'Density Heatmap', color: '#F59E0B', icon: Activity },
      { key: 'intersections', label: 'Intersection Node', color: '#3B82F6', icon: Crosshair },
      { key: 'traffic_violations', label: 'Violation Area', color: '#F59E0B', icon: ShieldAlert },
    ],
    []
  );

  return (
    <div
      className={`relative w-full overflow-hidden rounded-2xl border border-[#E5EAF0] bg-[#FFFFFF] shadow-sm ${
        fullHeight ? 'h-full min-h-[540px]' : 'h-[480px] sm:h-[540px] lg:h-[580px]'
      }`}
    >
      {/* MapLibre Canvas */}
      <div
        ref={mapContainerRef}
        data-testid="bengaluru-map-canvas"
        style={{ width: '100%', height: '100%', minHeight: '460px' }}
        className="w-full h-full"
      />

      {/* Top-Left Search & City Identification */}
      <div className="absolute top-3.5 left-3.5 z-10 flex flex-col gap-2 w-[calc(100%-1.75rem)] max-w-[330px] pointer-events-none">
        <div className="pointer-events-auto inline-flex items-center gap-1.5 self-start px-2.5 py-1 rounded-full bg-white/95 border border-[#E5EAF0] shadow-xs text-[11px] font-semibold text-[#172033]">
          <MapPin className="w-3.5 h-3.5 text-[#2563EB]" />
          <span>BENGALURU | KARNATAKA | INDIA</span>
        </div>

        {/* Location Search Input */}
        <div className="pointer-events-auto relative">
          <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-white/95 border border-[#E5EAF0] shadow-md backdrop-blur-xs">
            <Search className="w-4 h-4 text-[#64748B] shrink-0" />
            <input
              type="text"
              data-testid="bengaluru-search-input"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search MG Road, Silk Board, Electronic City..."
              className="w-full bg-transparent text-xs text-[#172033] placeholder-[#64748B] focus:outline-none"
            />
            {searchQuery && (
              <button
                onClick={() => {
                  setSearchQuery('');
                  setSearchResults([]);
                }}
                className="text-[#64748B] hover:text-[#172033] cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
            <button
              onClick={resetBengaluruView}
              title="Reset to Bengaluru Center (12.9716, 77.5946)"
              className="p-1 rounded-lg hover:bg-[#F0F4F8] text-[#2563EB] cursor-pointer"
            >
              <Compass className="w-3.5 h-3.5" />
            </button>
          </div>

          {(searchResults.length > 0 || searching) && (
            <div className="absolute left-0 right-0 mt-1.5 max-h-60 overflow-y-auto rounded-xl bg-white border border-[#E5EAF0] shadow-xl z-30">
              {searching && (
                <div className="px-3 py-2 text-xs text-[#64748B]">Searching Bengaluru OSM...</div>
              )}
              {searchResults.map((res) => (
                <button
                  key={res.id}
                  data-testid={`search-result-${res.name}`}
                  onClick={() => handleSelectSearchResult(res)}
                  className="w-full text-left px-3 py-2 hover:bg-[#F5F7FA] border-b border-[#E5EAF0] last:border-0 transition cursor-pointer"
                >
                  <div className="text-xs font-semibold text-[#172033] flex items-center justify-between gap-2">
                    <span className="truncate">{res.name}</span>
                    <span className="text-[10px] uppercase px-1.5 py-0.5 rounded-md bg-[#EFF6FF] text-[#2563EB] font-medium shrink-0">
                      {res.type}
                    </span>
                  </div>
                  <div className="text-[11px] text-[#64748B] truncate">{res.subtitle}</div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Top-Center Operating Mode Badge */}
      <div className="absolute top-3.5 left-1/2 -translate-x-1/2 z-10 hidden xl:flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/95 border border-[#E5EAF0] shadow-xs text-[11px] font-medium text-[#172033]">
        <span
          className={`w-2 h-2 rounded-full ${
            mode === 'SIMULATION'
              ? 'bg-[#2563EB] animate-pulse'
              : mode === 'LIVE'
              ? 'bg-[#10B981]'
              : 'bg-[#0D9488]'
          }`}
        />
        <span>
          {mode === 'SIMULATION'
            ? 'SIMULATION MODE (Synthetic Waves on Real Bengaluru Roads)'
            : mode === 'LIVE'
            ? 'LIVE DATA MODE'
            : `HISTORICAL DATA (${dashboard?.data_period?.start || '...'} to ${dashboard?.data_period?.end || '...'})`}
        </span>
      </div>

      {/* Top-Right Layers Drawer + Compact Legend */}
      <div className="absolute top-3.5 right-3.5 z-10 flex flex-col items-end gap-2">
        <button
          onClick={() => setLayerDrawerOpen((v) => !v)}
          className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/95 border border-[#E5EAF0] text-xs font-semibold text-[#172033] hover:border-[#2563EB] shadow-md cursor-pointer transition"
        >
          <Layers className="w-3.5 h-3.5 text-[#2563EB]" />
          <span>Map Layers</span>
        </button>

        {layerDrawerOpen && (
          <div className="w-60 bg-white border border-[#E5EAF0] rounded-2xl shadow-xl p-3 text-xs space-y-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B] border-b border-[#E5EAF0] pb-1.5">
              Geospatial Layers
            </div>
            {[
              ['road_network', 'OSM Road Network'],
              ['traffic_density', 'Corridor Monitoring'],
              ['congestion_heatmap', 'Congestion Heatmap'],
              ['accident_hotspots', 'Accident Hotspots'],
              ['traffic_signals', 'Traffic Signals (OSM)'],
              ['intersections', 'Important Intersections'],
              ['traffic_violations', 'Traffic Violations'],
              ['traffic_incidents', 'Incident Markers'],
            ].map(([k, label]) => {
              const supported = supportedLayers[k] !== false;
              return (
                <label
                  key={k}
                  className={`flex items-center justify-between gap-2 py-0.5 ${
                    supported ? 'cursor-pointer text-[#172033]' : 'opacity-45 cursor-not-allowed text-[#64748B]'
                  }`}
                >
                  <span>{label}</span>
                  <input
                    type="checkbox"
                    disabled={!supported}
                    checked={!!visibleLayers[k]}
                    onChange={() =>
                      setVisibleLayers((prev) => ({ ...prev, [k]: !prev[k] }))
                    }
                    className="accent-[#2563EB] rounded"
                  />
                </label>
              );
            })}
            <div className="pt-2 border-t border-[#E5EAF0] text-[11px] text-[#64748B] space-y-1">
              <div className="flex items-center gap-2"><span className="w-2.5 h-2 rounded-full bg-[#10B981]" /> Smooth (&lt;35%)</div>
              <div className="flex items-center gap-2"><span className="w-2.5 h-2 rounded-full bg-[#F59E0B]" /> Moderate (35–65%)</div>
              <div className="flex items-center gap-2"><span className="w-2.5 h-2 rounded-full bg-[#F97316]" /> Heavy (65–85%)</div>
              <div className="flex items-center gap-2"><span className="w-2.5 h-2 rounded-full bg-[#EF4444]" /> Severe (&ge;85%)</div>
            </div>
          </div>
        )}

        {/* Compact Light Map Legend */}
        <div className="hidden md:flex flex-col gap-1.5 bg-white/95 border border-[#E5EAF0] rounded-2xl p-2.5 shadow-sm backdrop-blur-xs">
          {legendEntries.map((item) => {
            const Icon = item.icon;
            const supported = supportedLayers[item.key] !== false;
            if (!supported) return null;
            const active = !!visibleLayers[item.key];
            return (
              <button
                key={item.key}
                onClick={() =>
                  setVisibleLayers((prev) => ({ ...prev, [item.key]: !prev[item.key] }))
                }
                title={`Toggle ${item.label}`}
                className={`flex items-center gap-2 text-left text-[11px] font-medium transition cursor-pointer ${
                  active ? 'text-[#172033]' : 'text-[#94A3B8]'
                }`}
              >
                <span
                  className="w-5 h-5 rounded-lg flex items-center justify-center shrink-0 border"
                  style={{
                    backgroundColor: active ? `${item.color}14` : '#F5F7FA',
                    borderColor: active ? `${item.color}55` : '#E5EAF0',
                  }}
                >
                  <Icon className="w-3 h-3" style={{ color: active ? item.color : '#94A3B8' }} />
                </span>
                <span className="max-w-[125px] leading-tight truncate">{item.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Selected Object Inspector Card */}
      {selectedObject && (
        <div
          data-testid="selected-object-callout"
          className="absolute bottom-3.5 left-3.5 z-20 w-80 max-w-[calc(100%-4rem)] bg-white/95 border border-[#E5EAF0] rounded-2xl p-3.5 text-xs shadow-xl backdrop-blur-xs"
        >
          <div className="flex items-start justify-between gap-2 border-b border-[#E5EAF0] pb-2 mb-2.5">
            <div className="min-w-0">
              <div className="text-[10px] uppercase tracking-wider text-[#2563EB] font-semibold">
                Selected {selectedObject.kind}
              </div>
              <div className="font-semibold text-sm text-[#172033] leading-snug truncate">
                {selectedObject.title}
              </div>
              {selectedObject.subtitle && (
                <div className="text-[11px] text-[#64748B] truncate">{selectedObject.subtitle}</div>
              )}
            </div>
            <button
              onClick={() => onSelectObject(null)}
              className="p-1 rounded-lg text-[#64748B] hover:bg-[#F0F4F8] hover:text-[#172033] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="grid grid-cols-2 gap-2 font-mono-num text-[11px]">
            <div className="bg-[#F5F7FA] rounded-lg px-2 py-1.5">
              <div className="text-[10px] font-sans text-[#64748B]">Coordinates</div>
              <div className="font-semibold text-[#172033]">
                {selectedObject.lat.toFixed(4)}, {selectedObject.lon.toFixed(4)}
              </div>
            </div>
            {selectedObject.properties.congestion_level !== undefined &&
              selectedObject.properties.congestion_level !== null && (
                <div className="bg-[#F5F7FA] rounded-lg px-2 py-1.5">
                  <div className="text-[10px] font-sans text-[#64748B]">Congestion</div>
                  <div className="font-semibold text-[#F59E0B]">
                    {Number(selectedObject.properties.congestion_level).toFixed(1)}%
                  </div>
                </div>
              )}
            {selectedObject.properties.average_speed !== undefined &&
              selectedObject.properties.average_speed !== null && (
                <div className="bg-[#F5F7FA] rounded-lg px-2 py-1.5">
                  <div className="text-[10px] font-sans text-[#64748B]">Avg Speed</div>
                  <div className="font-semibold text-[#2563EB]">
                    {Number(selectedObject.properties.average_speed).toFixed(1)} km/h
                  </div>
                </div>
              )}
            {selectedObject.properties.traffic_volume !== undefined &&
              selectedObject.properties.traffic_volume !== null && (
                <div className="bg-[#F5F7FA] rounded-lg px-2 py-1.5">
                  <div className="text-[10px] font-sans text-[#64748B]">Volume</div>
                  <div className="font-semibold text-[#16A34A]">
                    {Number(selectedObject.properties.traffic_volume).toLocaleString()}
                  </div>
                </div>
              )}
            {selectedObject.properties.record_count !== undefined && (
              <div className="bg-[#F5F7FA] rounded-lg px-2 py-1.5">
                <div className="text-[10px] font-sans text-[#64748B]">Historical Count</div>
                <div className="font-semibold text-[#EF4444]">
                  {selectedObject.properties.record_count}
                </div>
              </div>
            )}
          </div>
          {selectedObject.properties.source && (
            <div className="mt-2 pt-2 border-t border-[#E5EAF0] text-[10px] text-[#64748B] truncate">
              Source: {selectedObject.properties.source}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
