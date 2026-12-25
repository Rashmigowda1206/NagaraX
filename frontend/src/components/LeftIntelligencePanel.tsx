import {
  ArrowDown,
  ArrowUp,
  Car,
  CloudRain,
  Gauge,
  MapPinned,
  Radio,
  ShieldAlert,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { CorridorSummary, DashboardResponse } from '../types/api';

interface LeftIntelligencePanelProps {
  dashboard: DashboardResponse | null;
  onSelectCorridor: (corridor: CorridorSummary) => void;
}

const LIGHT_TOOLTIP = {
  backgroundColor: '#FFFFFF',
  borderColor: '#E5EAF0',
  borderRadius: '10px',
  fontSize: '12px',
  color: '#172033',
  boxShadow: '0 4px 16px rgba(15, 23, 42, 0.08)',
};

function RadialIndexGauge({ value, condition }: { value: number | null; condition: string }) {
  const numeric = value ?? 0;
  const radius = 40;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (Math.min(100, Math.max(0, numeric)) / 100) * circumference;

  const normalized = condition.toLowerCase();
  const badgeClasses = normalized.includes('severe')
    ? 'bg-[#FEF2F2] text-[#DC2626] border-[#FECACA]'
    : normalized.includes('heavy')
    ? 'bg-[#FFF7ED] text-[#EA580C] border-[#FED7AA]'
    : normalized.includes('moderate')
    ? 'bg-[#FFFBEB] text-[#D97706] border-[#FDE68A]'
    : normalized.includes('smooth') || normalized.includes('normal')
    ? 'bg-[#ECFDF5] text-[#059669] border-[#A7F3D0]'
    : 'bg-[#F0F4F8] text-[#475569] border-[#E5EAF0]';

  return (
    <div className="flex flex-col items-center shrink-0">
      <div className="relative flex items-center justify-center w-24 h-24 shrink-0">
        <svg className="w-24 h-24 -rotate-90" viewBox="0 0 100 100">
          <circle
            cx="50"
            cy="50"
            r={radius}
            fill="none"
            stroke="#E5EAF0"
            strokeWidth="7"
          />
          <circle
            cx="50"
            cy="50"
            r={radius}
            fill="none"
            stroke="url(#mobilityIndexGrad)"
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
          />
          <defs>
            <linearGradient id="mobilityIndexGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#2563EB" />
              <stop offset="100%" stopColor="#10B981" />
            </linearGradient>
          </defs>
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-mono-num text-xl font-bold text-[#172033] leading-none">
            {value !== null ? value.toFixed(1) : '--'}
          </span>
          <span className="text-[9px] font-medium text-[#64748B] mt-0.5">/ 100</span>
        </div>
      </div>
      <span
        className={`mt-2 px-2 py-0.5 rounded-full text-[10px] font-semibold border whitespace-nowrap ${badgeClasses}`}
      >
        {condition}
      </span>
    </div>
  );
}

function TrendAnalyticsCard({
  title,
  value,
  trendDir,
  data,
  dataKey,
  stroke,
}: {
  title: string;
  value: string;
  trendDir: 'up' | 'down';
  data: any[];
  dataKey: string;
  stroke: string;
}) {
  return (
    <div className="mobility-card p-4 flex flex-col justify-between h-full">
      <div className="flex items-start justify-between gap-2 mb-3">
        <div>
          <div className="text-xs font-medium text-[#64748B]">{title}</div>
          <div className="font-mono-num text-lg font-bold text-[#172033] mt-0.5">{value}</div>
        </div>
        <span
          className={`w-7 h-7 rounded-lg flex items-center justify-center ${
            trendDir === 'up'
              ? 'bg-[#FEF2F2] text-[#EF4444]'
              : 'bg-[#ECFDF5] text-[#10B981]'
          }`}
        >
          {trendDir === 'up' ? <ArrowUp className="w-4 h-4" /> : <ArrowDown className="w-4 h-4" />}
        </span>
      </div>
      <div className="h-28 w-full">
        {data.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" hide />
              <Tooltip contentStyle={LIGHT_TOOLTIP} />
              <Line
                type="monotone"
                dataKey={dataKey}
                stroke={stroke}
                strokeWidth={2.2}
                dot={{ r: 2.5, fill: '#FFFFFF', stroke, strokeWidth: 2 }}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-full flex items-center justify-center text-xs text-[#64748B] bg-[#F5F7FA] rounded-xl">
            No trend data in current mode
          </div>
        )}
      </div>
    </div>
  );
}

export function LeftIntelligencePanel({
  dashboard,
  onSelectCorridor,
}: LeftIntelligencePanelProps) {
  const idx = dashboard?.city_general_index;
  const kpis = dashboard?.kpis;
  const series = dashboard?.trends?.monthly || dashboard?.trends?.daily || [];
  const topCorridors = (dashboard?.corridors || []).slice(0, 4);

  const badgeStyle = (cat: string) => {
    if (cat === 'RED') return { color: '#EF4444', bg: '#FEF2F2', label: 'Severe' };
    if (cat === 'ORANGE') return { color: '#EA580C', bg: '#FFF7ED', label: 'Heavy' };
    if (cat === 'YELLOW') return { color: '#D97706', bg: '#FFFBEB', label: 'Moderate' };
    return { color: '#16A34A', bg: '#F0FDF4', label: 'Smooth' };
  };

  return (
    <section className="space-y-5">
      {/* Section D: Analytics Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        {/* City General Index + Monthly Traffic Volume */}
        <div className="mobility-card p-5 flex flex-col justify-between">
          <div className="flex items-start justify-between gap-2 pb-3 border-b border-[#E5EAF0]">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#2563EB]">
                BENGALURU TRAFFIC INDEX
              </div>
              <h3 className="text-base font-semibold text-[#172033] mt-0.5">
                Mobility Performance:{' '}
                <span className="font-mono-num text-[#2563EB]">
                  {idx?.index_value !== null && idx?.index_value !== undefined
                    ? idx.index_value.toFixed(1)
                    : '--'}
                </span>
              </h3>
            </div>
            <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#F0F4F8] text-[#172033] border border-[#E5EAF0]">
              {dashboard?.mode || 'HISTORICAL'}
            </span>
          </div>

          <div className="flex items-center gap-4 my-4">
            <RadialIndexGauge
              value={idx?.index_value ?? null}
              condition={idx?.overall_condition || 'Loading'}
            />

            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between text-xs text-[#64748B] mb-1.5">
                <span>Monthly Volume</span>
                <span className="font-mono-num font-semibold text-[#2563EB]">
                  {kpis?.traffic_volume !== null && kpis?.traffic_volume !== undefined
                    ? `${(kpis.traffic_volume / 1000).toFixed(1)}k`
                    : '--'}
                </span>
              </div>
              <div className="h-24 w-full">
                {series.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={series}>
                      <CartesianGrid stroke="#E5EAF0" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="label" hide />
                      <YAxis hide />
                      <Tooltip contentStyle={LIGHT_TOOLTIP} />
                      <Bar dataKey="volume" fill="#2563EB" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-xs text-[#64748B] bg-[#F5F7FA] rounded-xl">
                    Awaiting observations
                  </div>
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2 pt-3 border-t border-[#E5EAF0] text-center">
            <div className="bg-[#F5F7FA] rounded-xl p-2">
              <div className="text-[10px] font-medium text-[#64748B]">Congestion</div>
              <div className="font-mono-num text-xs font-bold text-[#F59E0B] mt-0.5">
                {kpis?.congestion_percentage !== null && kpis?.congestion_percentage !== undefined
                  ? `${kpis.congestion_percentage.toFixed(1)}%`
                  : '--'}
              </div>
            </div>
            <div className="bg-[#F5F7FA] rounded-xl p-2">
              <div className="text-[10px] font-medium text-[#64748B]">Avg Speed</div>
              <div className="font-mono-num text-xs font-bold text-[#2563EB] mt-0.5">
                {kpis?.average_speed_kph !== null && kpis?.average_speed_kph !== undefined
                  ? `${kpis.average_speed_kph.toFixed(1)} km/h`
                  : '--'}
              </div>
            </div>
            <div className="bg-[#F5F7FA] rounded-xl p-2">
              <div className="text-[10px] font-medium text-[#64748B]">Corridors</div>
              <div className="font-mono-num text-xs font-bold text-[#10B981] mt-0.5">
                {kpis?.monitored_locations ?? 0}
              </div>
            </div>
          </div>

          <div className="mt-2.5 text-[11px] text-[#64748B] truncate" title={idx?.formula}>
            Formula: {idx?.formula}
          </div>
        </div>

        {/* 2x2 Trend Sparkline Grid */}
        <div className="xl:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-4">
          <TrendAnalyticsCard
            title="Congestion Trend"
            value={
              kpis?.congestion_percentage !== null && kpis?.congestion_percentage !== undefined
                ? `${kpis.congestion_percentage.toFixed(1)}%`
                : '--'
            }
            trendDir="up"
            data={series}
            dataKey="congestion"
            stroke="#F59E0B"
          />
          <TrendAnalyticsCard
            title="Average Speed Trend"
            value={
              kpis?.average_speed_kph !== null && kpis?.average_speed_kph !== undefined
                ? `${kpis.average_speed_kph.toFixed(1)} km/h`
                : '--'
            }
            trendDir="down"
            data={series}
            dataKey="speed"
            stroke="#2563EB"
          />
          <TrendAnalyticsCard
            title="Incident Reports"
            value={`${kpis?.active_incidents ?? 0}`}
            trendDir="up"
            data={series}
            dataKey="incidents"
            stroke="#EF4444"
          />
          <TrendAnalyticsCard
            title="Traffic Volume Trend"
            value={
              kpis?.traffic_volume !== null && kpis?.traffic_volume !== undefined
                ? kpis.traffic_volume.toLocaleString()
                : '--'
            }
            trendDir="down"
            data={series}
            dataKey="volume"
            stroke="#0D9488"
          />
        </div>
      </div>

      {/* Operational Indicators Strip + Key Monitored Corridors */}
      <div className="grid grid-cols-1 xl:grid-cols-4 gap-4">
        <div className="mobility-card p-4 flex flex-col justify-between gap-2.5">
          <div className="text-xs font-semibold text-[#172033]">Infrastructure Signals</div>
          <div className="space-y-2 text-xs">
            <div className="flex items-center justify-between p-2 rounded-xl bg-[#F5F7FA]">
              <span className="flex items-center gap-2 text-[#64748B]">
                <ShieldAlert className="w-4 h-4 text-[#EF4444]" /> High Congestion Zones
              </span>
              <span className="font-mono-num font-bold text-[#172033]">
                {kpis?.high_congestion_locations ?? 0}
              </span>
            </div>
            <div className="flex items-center justify-between p-2 rounded-xl bg-[#F5F7FA]">
              <span className="flex items-center gap-2 text-[#64748B]">
                <Radio className="w-4 h-4 text-[#0D9488]" /> OSM Traffic Signals
              </span>
              <span className="font-mono-num font-bold text-[#172033]">
                {kpis?.traffic_signal_locations ?? 0}
              </span>
            </div>
            <div className="flex items-center justify-between p-2 rounded-xl bg-[#F5F7FA]">
              <span className="flex items-center gap-2 text-[#64748B]">
                <CloudRain className="w-4 h-4 text-[#2563EB]" /> Bengaluru Weather
              </span>
              <span className="font-mono-num font-bold text-[#172033]">
                {dashboard?.weather?.temperature_c !== null && dashboard?.weather?.temperature_c !== undefined
                  ? `${dashboard.weather.temperature_c}°C`
                  : 'Sync'}
              </span>
            </div>
          </div>
        </div>

        <div className="xl:col-span-3 mobility-card p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <MapPinned className="w-4 h-4 text-[#2563EB]" />
              <h3 className="text-sm font-semibold text-[#172033]">
                Key Bengaluru Corridor Observation Cards
              </h3>
            </div>
            <span className="text-xs text-[#64748B]">Click a corridor to focus map</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {topCorridors.length > 0 ? (
              topCorridors.map((c) => {
                const st = badgeStyle(c.congestion_category);
                return (
                  <button
                    key={`${c.road_name}-${c.area_name}`}
                    onClick={() => onSelectCorridor(c)}
                    className="text-left rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] hover:border-[#2563EB] hover:bg-white p-3 transition cursor-pointer group flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="text-xs font-semibold text-[#172033] truncate group-hover:text-[#2563EB]">
                          {c.road_name}
                        </span>
                        <span
                          className="text-[10px] font-semibold px-1.5 py-0.5 rounded-md shrink-0"
                          style={{ color: st.color, backgroundColor: st.bg }}
                        >
                          {c.congestion_level.toFixed(0)}%
                        </span>
                      </div>
                      <div className="text-[11px] text-[#64748B] truncate mb-2">{c.area_name}</div>
                    </div>

                    <div>
                      <div className="flex items-center justify-between font-mono-num text-[11px] text-[#172033] mb-1.5">
                        <span className="flex items-center gap-1 text-[#2563EB]">
                          <Gauge className="w-3 h-3" /> {c.average_speed} km/h
                        </span>
                        <span className="flex items-center gap-1 text-[#64748B]">
                          <Car className="w-3 h-3" /> {c.traffic_volume.toLocaleString()}
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-[#E5EAF0] overflow-hidden">
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${Math.min(100, c.congestion_level)}%`,
                            backgroundColor: st.color,
                          }}
                        />
                      </div>
                      <div className="mt-1.5 text-[10px] font-medium text-[#64748B]">
                        Mode: {c.data_mode}
                      </div>
                    </div>
                  </button>
                );
              })
            ) : (
              <div className="col-span-full rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] p-4 text-center text-xs text-[#64748B]">
                Corridor observations available in Historical or Simulation mode.
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
