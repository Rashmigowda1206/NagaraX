import { useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Calendar,
  Car,
  CloudSun,
  Gauge,
  MapPin,
  Radio,
} from 'lucide-react';
import { AlarmPanel } from './components/AlarmPanel';
import { AuthModal } from './components/AuthModal';
import { BengaluruMap } from './components/BengaluruMap';
import { LeftIntelligencePanel } from './components/LeftIntelligencePanel';
import { NavigationDrawer } from './components/NavigationDrawer';
import { TopHeader } from './components/TopHeader';
import { apiFetch, getStoredUser, setStoredAuth } from './lib/api';
import { AnalyticsPages } from './pages/AnalyticsPages';
import { OperationsPages } from './pages/OperationsPages';
import type {
  AlarmItem,
  CorridorSummary,
  DashboardResponse,
  OperatingMode,
  PageId,
  SelectedMapObject,
  UserProfile,
} from './types/api';

export function App() {
  const [activePage, setActivePage] = useState<PageId>('overview');
  const [mode, setMode] = useState<OperatingMode>('HISTORICAL');
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [health, setHealth] = useState<any>(null);
  const [selectedObject, setSelectedObject] = useState<SelectedMapObject | null>(null);
  const [focusTarget, setFocusTarget] = useState<{
    lat: number;
    lon: number;
    zoom?: number;
    label?: string;
  } | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [user, setUser] = useState<UserProfile | null>(() => getStoredUser());
  const wsRef = useRef<WebSocket | null>(null);

  const loadDashboard = async (targetMode: OperatingMode = mode) => {
    try {
      const [dash, hlth] = await Promise.all([
        apiFetch<DashboardResponse>(`/api/dashboard?mode=${targetMode}`),
        apiFetch('/api/health'),
      ]);
      setDashboard(dash);
      setHealth(hlth);
    } catch {
      // handled gracefully in UI banners
    }
  };

  useEffect(() => {
    loadDashboard(mode);

    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    let pollTimer: number | null = null;

    if (mode === 'SIMULATION') {
      const applySimSnapshot = (sim: any) => {
        if (sim?.mode === 'SIMULATION') {
          setDashboard((prev) =>
            prev
              ? {
                  ...prev,
                  mode: 'SIMULATION',
                  is_simulated: true,
                  banner: sim.banner,
                  city_general_index: sim.city_index,
                  corridors: sim.corridors,
                  alarms: sim.alerts,
                  kpis: {
                    ...prev.kpis,
                    congestion_percentage: sim.summary.congestion_pct,
                    average_speed_kph: sim.summary.avg_speed_kph,
                    traffic_volume: sim.summary.total_volume,
                    monitored_locations: sim.summary.monitored_locations,
                    active_incidents: sim.summary.active_incidents,
                  },
                }
              : prev
          );
        }
      };

      const isServerlessHost =
        health?.realtime_transport === 'polling' ||
        (window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1');

      if (isServerlessHost) {
        let tick = 0;
        pollTimer = window.setInterval(async () => {
          tick += 1;
          try {
            const sim = await apiFetch(`/api/traffic/simulation-tick?tick=${tick}`);
            applySimSnapshot(sim);
          } catch {
            // handled gracefully if transient network error
          }
        }, 5000);
      } else {
        const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const ws = new WebSocket(`${proto}//${window.location.host}/ws/traffic?mode=SIMULATION`);
        ws.onmessage = (evt) => {
          try {
            applySimSnapshot(JSON.parse(evt.data));
          } catch {
            // ignore malformed frames
          }
        };
        wsRef.current = ws;
      }
    }

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      if (pollTimer !== null) {
        window.clearInterval(pollTimer);
      }
    };
  }, [mode, health?.realtime_transport]);

  const handleSelectCorridor = (c: CorridorSummary) => {
    setFocusTarget({ lat: c.lat, lon: c.lon, zoom: 14.2, label: c.road_name });
    setSelectedObject({
      kind: 'monitoring',
      title: c.road_name,
      subtitle: `${c.area_name} • ${c.data_mode}`,
      lat: c.lat,
      lon: c.lon,
      properties: c,
    });
    if (activePage !== 'overview' && activePage !== 'map') {
      setActivePage('overview');
    }
  };

  const handleSelectAlarm = (a: AlarmItem) => {
    if (a.lat && a.lon) {
      setFocusTarget({ lat: a.lat, lon: a.lon, zoom: 14.4, label: a.location });
    }
    setSelectedObject({
      kind: 'incident',
      title: a.title,
      subtitle: `${a.location} • ${a.status}`,
      lat: a.lat || 12.9716,
      lon: a.lon || 77.5946,
      properties: a,
    });
  };

  const handleLogout = async () => {
    try {
      await apiFetch('/api/auth/logout', { method: 'POST' });
    } catch {
      // clear locally anyway
    }
    setStoredAuth(null, null);
    setUser(null);
  };

  const isAnalyticsPage = ['density', 'congestion', 'hotspots', 'peak-hours', 'violations', 'road-network'].includes(
    activePage
  );

  const kpis = dashboard?.kpis;
  const idx = dashboard?.city_general_index;

  return (
    <div className="h-screen w-screen flex bg-[#F5F7FA] text-[#172033] overflow-hidden">
      {/* Persistent Fixed Left Sidebar on Desktop + Mobile Drawer */}
      <NavigationDrawer
        open={menuOpen}
        activePage={activePage}
        onSelect={setActivePage}
        onClose={() => setMenuOpen(false)}
      />

      {/* Right Main Column */}
      <div className="flex-1 min-w-0 flex flex-col h-full overflow-hidden">
        <TopHeader
          activePage={activePage}
          onNavigate={setActivePage}
          mode={mode}
          onModeChange={setMode}
          user={user}
          onOpenAuth={() => setAuthOpen(true)}
          onLogout={handleLogout}
          dataSourceHealth={dashboard?.kpis?.data_source_health || `${health?.counts?.datasets_imported ?? 0} Synced`}
          systemStatus={health?.status || 'ONLINE'}
          alarmCount={dashboard?.alarms?.length || 0}
          menuOpen={menuOpen}
          onToggleMenu={() => setMenuOpen((v) => !v)}
        />

        <AuthModal
          open={authOpen}
          user={user}
          onClose={() => setAuthOpen(false)}
          onLoginSuccess={(u) => setUser(u)}
        />

        {/* Mode Disclosure Strip */}
        {mode === 'SIMULATION' && (
          <div
            data-testid="simulation-banner"
            className="bg-[#EFF6FF] border-b border-[#BFDBFE] px-4 py-1.5 text-center text-xs font-medium text-[#2563EB] shrink-0"
          >
            SIMULATION MODE — Generating synthetic demonstration waves over verified Bengaluru road corridors (not real-world measurements)
          </div>
        )}
        {mode === 'LIVE' && (
          <div
            data-testid="live-banner"
            className="bg-[#FFFBEB] border-b border-[#FDE68A] px-4 py-1.5 text-center text-xs font-medium text-[#B45309] shrink-0"
          >
            {dashboard?.banner || 'LIVE DATA MODE — Open-Meteo active; TomTom Traffic Flow API not configured.'}
          </div>
        )}

        {/* Scrollable Workspace Content */}
        <main className="flex-1 min-h-0 overflow-y-auto">
          {activePage === 'overview' && (
            <div className="max-w-[1600px] mx-auto p-4 lg:p-6 space-y-5">
              {/* Section A: Overview Page Header */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-xl sm:text-2xl font-bold text-[#172033] tracking-tight">
                    Bengaluru Mobility Command Overview
                  </h2>
                  <p className="text-xs sm:text-sm text-[#64748B] mt-0.5">
                    Real-time geospatial corridor monitoring, traffic congestion intelligence, and historical incident telemetry.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#E5EAF0] text-[#172033] font-medium shadow-2xs">
                    <MapPin className="w-3.5 h-3.5 text-[#2563EB]" />
                    BENGALURU | KARNATAKA | INDIA
                  </span>
                  <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#E5EAF0] text-[#64748B] font-mono-num shadow-2xs">
                    <Calendar className="w-3.5 h-3.5 text-[#0D9488]" />
                    {dashboard?.data_period?.start && dashboard?.data_period?.end
                      ? `${dashboard.data_period.start} to ${dashboard.data_period.end}`
                      : mode}
                  </span>
                  {dashboard?.weather?.temperature_c !== undefined && dashboard?.weather?.temperature_c !== null && (
                    <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#E5EAF0] text-[#172033] font-mono-num shadow-2xs">
                      <CloudSun className="w-3.5 h-3.5 text-[#F59E0B]" />
                      {dashboard.weather.temperature_c}°C • {dashboard.weather.weather_label}
                    </span>
                  )}
                </div>
              </div>

              {/* Section B: Horizontal KPI Cards Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
                <div className="mobility-card p-4 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-xs font-medium text-[#64748B]">
                    <span>Traffic Index</span>
                    <span className="w-8 h-8 rounded-xl bg-[#EFF6FF] flex items-center justify-center">
                      <Activity className="w-4 h-4 text-[#2563EB]" />
                    </span>
                  </div>
                  <div className="font-mono-num text-2xl font-bold text-[#172033] mt-2">
                    {idx?.index_value !== null && idx?.index_value !== undefined ? idx.index_value.toFixed(1) : '--'}
                  </div>
                  <div className="text-[11px] font-medium text-[#2563EB] mt-1">
                    {idx?.overall_condition || 'Loading'}
                  </div>
                </div>

                <div className="mobility-card p-4 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-xs font-medium text-[#64748B]">
                    <span>Avg Traffic Volume</span>
                    <span className="w-8 h-8 rounded-xl bg-[#ECFDF5] flex items-center justify-center">
                      <Car className="w-4 h-4 text-[#10B981]" />
                    </span>
                  </div>
                  <div className="font-mono-num text-2xl font-bold text-[#172033] mt-2">
                    {kpis?.traffic_volume !== null && kpis?.traffic_volume !== undefined
                      ? kpis.traffic_volume.toLocaleString()
                      : '--'}
                  </div>
                  <div className="text-[11px] text-[#64748B] mt-1">
                    Across {kpis?.monitored_locations ?? 0} monitored corridors
                  </div>
                </div>

                <div className="mobility-card p-4 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-xs font-medium text-[#64748B]">
                    <span>Average Speed</span>
                    <span className="w-8 h-8 rounded-xl bg-[#F0FDFA] flex items-center justify-center">
                      <Gauge className="w-4 h-4 text-[#0D9488]" />
                    </span>
                  </div>
                  <div className="font-mono-num text-2xl font-bold text-[#172033] mt-2">
                    {kpis?.average_speed_kph !== null && kpis?.average_speed_kph !== undefined
                      ? `${kpis.average_speed_kph.toFixed(1)} km/h`
                      : '--'}
                  </div>
                  <div className="text-[11px] text-[#64748B] mt-1">
                    {kpis?.osm_roads_count ?? 0} OSM road links mapped
                  </div>
                </div>

                <div className="mobility-card p-4 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-xs font-medium text-[#64748B]">
                    <span>Congestion Level</span>
                    <span className="w-8 h-8 rounded-xl bg-[#FFFBEB] flex items-center justify-center">
                      <Radio className="w-4 h-4 text-[#F59E0B]" />
                    </span>
                  </div>
                  <div className="font-mono-num text-2xl font-bold text-[#172033] mt-2">
                    {kpis?.congestion_percentage !== null && kpis?.congestion_percentage !== undefined
                      ? `${kpis.congestion_percentage.toFixed(1)}%`
                      : '--'}
                  </div>
                  <div className="text-[11px] text-[#F59E0B] font-medium mt-1">
                    {kpis?.high_congestion_locations ?? 0} high-congestion zones
                  </div>
                </div>

                <div className="mobility-card p-4 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-xs font-medium text-[#64748B]">
                    <span>{mode === 'SIMULATION' ? 'Simulated Alerts' : 'Incident Reports'}</span>
                    <span className="w-8 h-8 rounded-xl bg-[#FEF2F2] flex items-center justify-center">
                      <AlertTriangle className="w-4 h-4 text-[#EF4444]" />
                    </span>
                  </div>
                  <div className="font-mono-num text-2xl font-bold text-[#172033] mt-2">
                    {kpis?.active_incidents ?? 0}
                  </div>
                  <div className="text-[11px] text-[#64748B] mt-1">
                    {kpis?.traffic_signal_locations ?? 0} OSM signals mapped
                  </div>
                </div>
              </div>

              {/* Section C: Main Bengaluru Geospatial Map */}
              <BengaluruMap
                mode={mode}
                dashboard={dashboard}
                selectedObject={selectedObject}
                onSelectObject={setSelectedObject}
                focusTarget={focusTarget}
              />

              {/* Section D: Balanced Analytics & Corridor Insights */}
              <LeftIntelligencePanel
                dashboard={dashboard}
                onSelectCorridor={handleSelectCorridor}
              />

              {/* Section E: Incidents & Real-Time Alarm Display Table */}
              <AlarmPanel
                alarms={dashboard?.alarms || []}
                mode={mode}
                user={user}
                onSelectAlarm={handleSelectAlarm}
                onRefresh={() => loadDashboard(mode)}
              />
            </div>
          )}

          {activePage === 'map' && (
            <div className="h-full p-4 lg:p-6">
              <BengaluruMap
                mode={mode}
                dashboard={dashboard}
                selectedObject={selectedObject}
                onSelectObject={setSelectedObject}
                focusTarget={focusTarget}
                fullHeight
              />
            </div>
          )}

          {isAnalyticsPage && (
            <AnalyticsPages
              page={activePage as any}
              mode={mode}
              onNavigate={setActivePage}
            />
          )}

          {!['overview', 'map'].includes(activePage) && !isAnalyticsPage && (
            <OperationsPages
              page={activePage as any}
              mode={mode}
              user={user}
              onOpenAuth={() => setAuthOpen(true)}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
