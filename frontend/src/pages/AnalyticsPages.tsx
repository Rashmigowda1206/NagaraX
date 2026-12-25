import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertCircle, Flame, Info, Network, RefreshCw, ShieldAlert } from 'lucide-react';
import { apiFetch } from '../lib/api';
import type { OperatingMode, PageId } from '../types/api';

interface AnalyticsPageProps {
  page: Extract<PageId, 'density' | 'congestion' | 'hotspots' | 'peak-hours' | 'violations' | 'road-network'>;
  mode: OperatingMode;
  onNavigate: (p: PageId) => void;
}

const CHART_TOOLTIP = {
  backgroundColor: '#FFFFFF',
  borderColor: '#E5EAF0',
  borderRadius: '10px',
  fontSize: '12px',
  color: '#172033',
  boxShadow: '0 4px 16px rgba(15, 23, 42, 0.08)',
};

const PAGE_DESCRIPTIONS: Record<AnalyticsPageProps['page'], string> = {
  density: 'Vehicle volume, capacity utilization, speed, and weather correlations across Bengaluru corridors.',
  congestion: 'Configurable congestion severity thresholds, Travel Time Index, and road-level rankings.',
  hotspots: 'Geospatial accident concentration detection and exposure-normalized risk comparison.',
  'peak-hours': 'Day-of-week, weekday vs. weekend, monthly patterns, and recurring bottleneck frequency.',
  violations: 'Area-level traffic violation counts and signal compliance telemetry.',
  'road-network': 'OpenStreetMap structural road topology, intersection density, and NetworkX centrality.',
};

export function AnalyticsPages({ page, mode, onNavigate }: AnalyticsPageProps) {
  const [data, setData] = useState<any>(null);
  const [accidentsData, setAccidentsData] = useState<any>(null);
  const [loadedPage, setLoadedPage] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [areaFilter, setAreaFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [thresholds, setThresholds] = useState({ moderate: 35, heavy: 65, severe: 85 });

  const load = async () => {
    setLoading(true);
    setData(null);
    setError(null);
    try {
      if (page === 'density') {
        const qs = new URLSearchParams();
        if (areaFilter) qs.set('area', areaFilter);
        if (categoryFilter) qs.set('category', categoryFilter);
        setData(await apiFetch(`/api/traffic?${qs.toString()}`));
      } else if (page === 'congestion') {
        const qs = new URLSearchParams({
          mode,
          moderate_min: String(thresholds.moderate),
          heavy_min: String(thresholds.heavy),
          severe_min: String(thresholds.severe),
        });
        if (areaFilter) qs.set('area', areaFilter);
        setData(await apiFetch(`/api/congestion?${qs.toString()}`));
      } else if (page === 'hotspots') {
        const [hs, acc] = await Promise.all([apiFetch('/api/hotspots'), apiFetch('/api/accidents')]);
        setData(hs);
        setAccidentsData(acc);
      } else if (page === 'peak-hours') {
        const qs = areaFilter ? `?area=${encodeURIComponent(areaFilter)}` : '';
        setData(await apiFetch(`/api/peak-hours${qs}`));
      } else if (page === 'violations') {
        const qs = areaFilter ? `?area=${encodeURIComponent(areaFilter)}` : '';
        setData(await apiFetch(`/api/violations${qs}`));
      } else if (page === 'road-network') {
        setData(await apiFetch('/api/road-network'));
      }
      setLoadedPage(page);
    } catch (e: any) {
      setError(e.message);
      setLoadedPage(page);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [page, mode]);

  const rerunHotspots = async () => {
    setLoading(true);
    try {
      await apiFetch('/api/hotspots/detect', { method: 'POST' });
      await load();
    } catch (e: any) {
      setError(e.message);
      setLoading(false);
    }
  };

  return (
    <div className="max-w-[1600px] mx-auto p-4 lg:p-6 space-y-5">
      {/* Page Header & Filters */}
      <div className="mobility-card p-4 lg:p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#2563EB]">
            Bengaluru Mobility Analytics
          </div>
          <h2 className="text-xl font-bold text-[#172033] capitalize mt-0.5">
            {page.replace('-', ' ')}
          </h2>
          <p className="text-xs text-[#64748B] mt-0.5">{PAGE_DESCRIPTIONS[page]}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {['density', 'congestion', 'peak-hours', 'violations'].includes(page) && (
            <input
              type="text"
              value={areaFilter}
              onChange={(e) => setAreaFilter(e.target.value)}
              placeholder="Filter area (e.g. Indiranagar, Whitefield)"
              className="px-3 py-2 mobility-input text-xs w-56"
            />
          )}
          {page === 'density' && (
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="px-3 py-2 mobility-input text-xs"
            >
              <option value="">All Categories</option>
              <option value="GREEN">GREEN (Smooth)</option>
              <option value="YELLOW">YELLOW (Moderate)</option>
              <option value="ORANGE">ORANGE (Heavy)</option>
              <option value="RED">RED (Severe)</option>
            </select>
          )}
          {page === 'congestion' && (
            <div className="flex items-center gap-1.5 bg-[#F5F7FA] border border-[#E5EAF0] rounded-xl px-2.5 py-1.5">
              <span className="text-[#64748B] font-medium">Thresholds:</span>
              <input
                type="number"
                value={thresholds.moderate}
                onChange={(e) => setThresholds({ ...thresholds, moderate: Number(e.target.value) })}
                className="w-12 bg-white border border-[#E5EAF0] px-1 py-0.5 rounded-md text-center font-mono-num text-[#D97706] font-semibold"
                title="Moderate min"
              />
              <input
                type="number"
                value={thresholds.heavy}
                onChange={(e) => setThresholds({ ...thresholds, heavy: Number(e.target.value) })}
                className="w-12 bg-white border border-[#E5EAF0] px-1 py-0.5 rounded-md text-center font-mono-num text-[#EA580C] font-semibold"
                title="Heavy min"
              />
              <input
                type="number"
                value={thresholds.severe}
                onChange={(e) => setThresholds({ ...thresholds, severe: Number(e.target.value) })}
                className="w-12 bg-white border border-[#E5EAF0] px-1 py-0.5 rounded-md text-center font-mono-num text-[#EF4444] font-semibold"
                title="Severe min"
              />
            </div>
          )}
          <button
            onClick={load}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold transition cursor-pointer shadow-xs"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Apply / Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-[#FEF2F2] border border-[#FECACA] text-xs font-medium text-[#EF4444]">
          {error}
        </div>
      )}

      {loading ? (
        <div className="mobility-card p-10 text-center text-sm font-medium text-[#64748B]">
          Loading verified Bengaluru analytics...
        </div>
      ) : null}

      {/* TRAFFIC DENSITY ANALYTICS */}
      {!loading && loadedPage === 'density' && page === 'density' && data && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="mobility-card p-5">
              <h3 className="text-sm font-semibold text-[#172033] mb-3">
                Average Traffic Volume by Bengaluru Area ({data.total_records?.toLocaleString()} records)
              </h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.area_summary}>
                    <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="area_name" tick={{ fill: '#64748B', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                    <Tooltip contentStyle={CHART_TOOLTIP} />
                    <Bar dataKey="avg_volume" name="Avg Daily Volume" fill="#2563EB" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mobility-card p-5">
              <h3 className="text-sm font-semibold text-[#172033] mb-3">
                Weather vs Traffic Volume &amp; Speed Correlation
              </h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.weather_correlation}>
                    <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="weather" tick={{ fill: '#64748B', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                    <Tooltip contentStyle={CHART_TOOLTIP} />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <Bar dataKey="avg_congestion" name="Avg Congestion (%)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="avg_speed_kph" name="Avg Speed (km/h)" fill="#0D9488" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="mobility-card overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#E5EAF0]">
              <h3 className="text-sm font-semibold text-[#172033]">
                Road-Wise Traffic Volume, Capacity Utilization &amp; Speed
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
                  <tr>
                    <th className="px-4 py-2.5">Road / Intersection</th>
                    <th className="px-4 py-2.5">Area</th>
                    <th className="px-4 py-2.5">Avg Volume</th>
                    <th className="px-4 py-2.5">Avg Speed (km/h)</th>
                    <th className="px-4 py-2.5">Capacity Util (%)</th>
                    <th className="px-4 py-2.5">Congestion (%)</th>
                    <th className="px-4 py-2.5">Pedestrian &amp; Cyclist</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EAF0]">
                  {data.road_summary.map((r: any) => (
                    <tr key={`${r.road_name}-${r.area_name}`} className="hover:bg-[#F5F7FA]">
                      <td className="px-4 py-2.5 font-semibold text-[#172033]">{r.road_name}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">{r.area_name}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#16A34A] font-medium">{r.avg_volume.toLocaleString()}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#2563EB] font-medium">{r.avg_speed_kph}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#172033]">{r.avg_capacity_util}%</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#F59E0B] font-bold">{r.avg_congestion}%</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#64748B]">{r.avg_pedestrian_cyclist}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* CONGESTION INTELLIGENCE */}
      {!loading && loadedPage === 'congestion' && page === 'congestion' && data && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="mobility-card p-5">
            <h3 className="text-sm font-semibold text-[#172033] mb-3">
              Congestion Severity Breakdown
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={Object.entries(data.category_distribution || {}).map(([name, value]) => ({
                      name,
                      value,
                    }))}
                    dataKey="value"
                    nameKey="name"
                    outerRadius={88}
                    label
                  >
                    {Object.keys(data.category_distribution || {}).map((k) => {
                      const c =
                        k === 'RED'
                          ? '#EF4444'
                          : k === 'ORANGE'
                          ? '#F97316'
                          : k === 'YELLOW'
                          ? '#F59E0B'
                          : '#10B981';
                      return <Cell key={k} fill={c} />;
                    })}
                  </Pie>
                  <Tooltip contentStyle={CHART_TOOLTIP} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="lg:col-span-2 mobility-card overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#E5EAF0]">
              <h3 className="text-sm font-semibold text-[#172033]">
                Bengaluru Corridor Congestion Rankings ({data.mode})
              </h3>
            </div>
            <div className="overflow-x-auto max-h-80">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold sticky top-0 border-b border-[#E5EAF0]">
                  <tr>
                    <th className="px-4 py-2.5">Rank</th>
                    <th className="px-4 py-2.5">Road / Intersection</th>
                    <th className="px-4 py-2.5">Area</th>
                    <th className="px-4 py-2.5">Avg Congestion</th>
                    <th className="px-4 py-2.5">Avg Speed</th>
                    <th className="px-4 py-2.5">Travel Time Index</th>
                    <th className="px-4 py-2.5">Category</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EAF0]">
                  {(data.rankings || []).map((r: any, idx: number) => (
                    <tr key={`${r.road_name}-${idx}`} className="hover:bg-[#F5F7FA]">
                      <td className="px-4 py-2.5 font-mono-num text-[#64748B]">#{idx + 1}</td>
                      <td className="px-4 py-2.5 font-semibold text-[#172033]">{r.road_name}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">{r.area_name}</td>
                      <td className="px-4 py-2.5 font-mono-num font-bold text-[#F59E0B]">
                        {(r.avg_congestion_level ?? r.congestion_level)?.toFixed(1)}%
                      </td>
                      <td className="px-4 py-2.5 font-mono-num text-[#2563EB]">
                        {(r.avg_speed_kph ?? r.average_speed)?.toFixed(1)} km/h
                      </td>
                      <td className="px-4 py-2.5 font-mono-num text-[#172033]">{r.avg_travel_time_index ?? r.travel_time_index}</td>
                      <td className="px-4 py-2.5 font-semibold text-[#172033]">{r.category ?? r.congestion_category}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ACCIDENT HOTSPOTS */}
      {!loading && loadedPage === 'hotspots' && page === 'hotspots' && data && (
        <>
          <div className="mobility-card p-4 border-l-4 border-l-[#F59E0B] flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-start gap-2.5">
              <Info className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold text-[#172033]">{data.distinction_note}</div>
                <div className="text-[#64748B] mt-0.5">
                  OpenCity BTP Crash CSV status:{' '}
                  <span className="text-[#2563EB] font-semibold">{accidentsData?.opencity_status}</span>.{' '}
                  {accidentsData?.uploaded_crash_records_count === 0 && (
                    <button
                      onClick={() => onNavigate('datasets')}
                      className="underline text-[#2563EB] hover:text-[#1D4ED8] cursor-pointer font-medium"
                    >
                      Upload OpenCity Crash CSV in Dataset Management
                    </button>
                  )}
                </div>
              </div>
            </div>
            <button
              onClick={rerunHotspots}
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#FEF2F2] border border-[#FECACA] text-[#EF4444] hover:bg-[#EF4444] hover:text-white font-semibold cursor-pointer transition"
            >
              <Flame className="w-3.5 h-3.5" /> Re-Run Hotspot Clustering
            </button>
          </div>

          <div className="mobility-card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
                  <tr>
                    <th className="px-4 py-2.5">Code</th>
                    <th className="px-4 py-2.5">Location / Corridor</th>
                    <th className="px-4 py-2.5">Area</th>
                    <th className="px-4 py-2.5">Classification</th>
                    <th className="px-4 py-2.5">Historical Count</th>
                    <th className="px-4 py-2.5">Exposure-Adjusted Risk</th>
                    <th className="px-4 py-2.5">Method</th>
                    <th className="px-4 py-2.5">Source &amp; Period</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EAF0]">
                  {(data.hotspots || []).map((h: any) => (
                    <tr key={h.hotspot_code} className="hover:bg-[#F5F7FA]">
                      <td className="px-4 py-2.5 font-mono-num text-[#EF4444] font-bold">{h.hotspot_code}</td>
                      <td className="px-4 py-2.5 font-semibold text-[#172033]">{h.location_label}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">{h.area_name}</td>
                      <td className="px-4 py-2.5">
                        <span className="px-2 py-0.5 rounded-full bg-[#FEF2F2] text-[#EF4444] text-[10px] font-semibold">
                          {h.classification_label}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 font-mono-num font-bold text-[#172033]">{h.record_count}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#D97706] font-semibold" title={h.exposure_note}>
                        {h.exposure_adjusted_risk ?? 'N/A'}
                      </td>
                      <td className="px-4 py-2.5 text-[#64748B]">{h.method}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">
                        <div className="text-[#172033]">{h.source}</div>
                        <div className="text-[11px]">{h.data_period}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* PEAK-HOUR ANALYTICS */}
      {!loading && loadedPage === 'peak-hours' && page === 'peak-hours' && data && (
        <>
          <div className="mobility-card p-4 border-l-4 border-l-[#2563EB] text-xs text-[#64748B] flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 text-[#2563EB] shrink-0 mt-0.5" />
            <span>{data.granularity_disclosure}</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="mobility-card p-5">
              <h3 className="text-sm font-semibold text-[#172033] mb-3">
                Weekday vs Weekend Traffic &amp; Congestion
              </h3>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0]">
                  <div className="text-[#64748B]">Weekday Avg Volume</div>
                  <div className="font-mono-num text-xl font-bold text-[#2563EB] mt-0.5">
                    {data.weekday_vs_weekend.weekday_avg_volume.toLocaleString()}
                  </div>
                  <div className="text-[#F59E0B] font-medium mt-1">
                    Congestion: {data.weekday_vs_weekend.weekday_avg_congestion}%
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0]">
                  <div className="text-[#64748B]">Weekend Avg Volume</div>
                  <div className="font-mono-num text-xl font-bold text-[#10B981] mt-0.5">
                    {data.weekday_vs_weekend.weekend_avg_volume.toLocaleString()}
                  </div>
                  <div className="text-[#D97706] font-medium mt-1">
                    Congestion: {data.weekday_vs_weekend.weekend_avg_congestion}%
                  </div>
                </div>
              </div>
              <div className="h-56 mt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.day_of_week_pattern}>
                    <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="day" tick={{ fill: '#64748B', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                    <Tooltip contentStyle={CHART_TOOLTIP} />
                    <Bar dataKey="avg_congestion" name="Avg Congestion (%)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mobility-card p-5">
              <h3 className="text-sm font-semibold text-[#172033] mb-3">
                Monthly Temporal Congestion Curve
              </h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.monthly_pattern}>
                    <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="month" tick={{ fill: '#64748B', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                    <Tooltip contentStyle={CHART_TOOLTIP} />
                    <Line type="monotone" dataKey="avg_congestion" name="Avg Congestion (%)" stroke="#2563EB" strokeWidth={2.2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="mobility-card overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#E5EAF0]">
              <h3 className="text-sm font-semibold text-[#172033]">
                Locations with Recurring Severe Congestion (&ge;85%)
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
                  <tr>
                    <th className="px-4 py-2.5">Road / Intersection</th>
                    <th className="px-4 py-2.5">Area</th>
                    <th className="px-4 py-2.5">Avg Volume</th>
                    <th className="px-4 py-2.5">Avg Congestion</th>
                    <th className="px-4 py-2.5">Severe Days Count</th>
                    <th className="px-4 py-2.5">Severe Frequency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EAF0]">
                  {data.recurring_high_congestion_roads.map((r: any) => (
                    <tr key={r.road_name} className="hover:bg-[#F5F7FA]">
                      <td className="px-4 py-2.5 font-semibold text-[#172033]">{r.road_name}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">{r.area_name}</td>
                      <td className="px-4 py-2.5 font-mono-num">{r.avg_volume.toLocaleString()}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#F59E0B] font-semibold">{r.avg_congestion}%</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#EF4444] font-bold">{r.severe_congestion_days}</td>
                      <td className="px-4 py-2.5 font-mono-num">{r.severe_frequency_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* TRAFFIC VIOLATIONS */}
      {!loading && loadedPage === 'violations' && page === 'violations' && data && (
        <>
          <div className="mobility-card p-4 border-l-4 border-l-[#F59E0B] flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-start gap-2.5">
              <ShieldAlert className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" />
              <span className="text-[#64748B]">
                OpenCity Bengaluru Traffic Violations records loaded:{' '}
                <strong className="text-[#172033]">{data.uploaded_violation_records}</strong>.{' '}
                {data.uploaded_violation_records === 0 &&
                  'Automatic scraping from data.opencity.in is blocked by Cloudflare challenge; upload downloaded BTP Violations CSV/Excel to populate exact offence categories without inventing street-level coordinates.'}
              </span>
            </div>
            <button
              onClick={() => onNavigate('datasets')}
              className="px-3.5 py-2 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold cursor-pointer shrink-0 transition"
            >
              Upload Violation CSV
            </button>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="mobility-card p-5">
              <h3 className="text-sm font-semibold text-[#172033] mb-3">
                Signal Non-Compliance Baseline (Kaggle Traffic Signal Compliance)
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.signal_compliance_baseline}>
                    <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="area_name" tick={{ fill: '#64748B', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                    <Tooltip contentStyle={CHART_TOOLTIP} />
                    <Bar dataKey="non_compliance_pct" name="Signal Non-Compliance (%)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mobility-card p-5">
              <h3 className="text-sm font-semibold text-[#172033] mb-3">
                Uploaded BTP Violation Categories
              </h3>
              {data.by_category.length === 0 ? (
                <div className="h-64 flex items-center justify-center text-xs text-[#64748B] bg-[#F5F7FA] rounded-xl text-center px-6">
                  Awaiting manual upload of OpenCity Bengaluru Traffic Police Violations dataset.
                </div>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.by_category}>
                      <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="category" tick={{ fill: '#64748B', fontSize: 10 }} />
                      <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                      <Tooltip contentStyle={CHART_TOOLTIP} />
                      <Bar dataKey="count" name="Violation Count" fill="#EF4444" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {/* ROAD NETWORK INTELLIGENCE */}
      {!loading && loadedPage === 'road-network' && page === 'road-network' && data && (
        <>
          <div className="mobility-card p-4 border-l-4 border-l-[#0D9488] text-xs text-[#64748B] flex items-center gap-2.5">
            <Network className="w-4 h-4 text-[#0D9488] shrink-0" />
            <span>{data.disclaimer}</span>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            {[
              ['OSM Roads Imported', data.summary.total_roads],
              ['Total Network Length', `${data.summary.total_length_km} km`],
              ['Major Intersections', data.summary.total_intersections],
              ['OSM Traffic Signals', data.summary.traffic_signals_mapped],
              ['Intersection Density', `${data.summary.intersection_density_per_km2} /km²`],
            ].map(([lbl, val]) => (
              <div key={String(lbl)} className="mobility-card p-4">
                <div className="text-xs font-medium text-[#64748B]">{lbl}</div>
                <div className="font-mono-num text-xl font-bold text-[#2563EB] mt-1">{val}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="mobility-card p-5">
              <h3 className="text-sm font-semibold text-[#172033] mb-3">
                Road Classification Length (km)
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.road_classification_distribution}>
                    <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="class" tick={{ fill: '#64748B', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                    <Tooltip contentStyle={CHART_TOOLTIP} />
                    <Bar dataKey="length_km" name="Total Length (km)" fill="#2563EB" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="mobility-card overflow-hidden">
              <div className="px-5 py-3.5 border-b border-[#E5EAF0]">
                <h3 className="text-sm font-semibold text-[#172033]">
                  Top Central Bengaluru Arterials (Betweenness &amp; Degree Centrality)
                </h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
                    <tr>
                      <th className="px-4 py-2.5">Road Name</th>
                      <th className="px-4 py-2.5">Class</th>
                      <th className="px-4 py-2.5">Length</th>
                      <th className="px-4 py-2.5">Degree</th>
                      <th className="px-4 py-2.5">Betweenness</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E5EAF0]">
                    {data.top_betweenness_roads.map((r: any) => (
                      <tr key={r.id} className="hover:bg-[#F5F7FA]">
                        <td className="px-4 py-2.5 font-semibold text-[#172033]">{r.name}</td>
                        <td className="px-4 py-2.5 text-[#64748B]">{r.highway_class}</td>
                        <td className="px-4 py-2.5 font-mono-num">{r.length_km} km</td>
                        <td className="px-4 py-2.5 font-mono-num text-[#2563EB]">{r.degree_centrality}</td>
                        <td className="px-4 py-2.5 font-mono-num text-[#0D9488] font-bold">{r.betweenness_centrality}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
