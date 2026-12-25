import { useEffect, useState } from 'react';
import {
  Brain,
  Cpu,
  Database,
  Download,
  FileSpreadsheet,
  Key,
  Lock,
  Play,
  Plus,
  RefreshCw,
  ShieldCheck,
  Upload,
  Users as UsersIcon,
} from 'lucide-react';
import { apiFetch, getStoredToken } from '../lib/api';
import type { OperatingMode, PageId, UserProfile } from '../types/api';

interface OperationsPagesProps {
  page: Extract<
    PageId,
    'predictions' | 'models' | 'incidents' | 'reports' | 'datasets' | 'data-sources' | 'settings' | 'users'
  >;
  mode: OperatingMode;
  user: UserProfile | null;
  onOpenAuth: () => void;
}

const OP_DESCRIPTIONS: Record<OperationsPagesProps['page'], string> = {
  predictions: 'Run statistical ML predictions for future corridor traffic volume and congestion category.',
  models: 'Chronological evaluation metrics, active model versions, and retraining controls.',
  incidents: 'Filter, inspect, acknowledge, and resolve historical or simulated traffic incidents.',
  reports: 'Download PDF, Excel, or CSV reports and browse Power BI analytical SQL views.',
  datasets: 'Central dataset registry, quality profiling, and CSV/Excel/GeoJSON/KML/PDF upload wizard.',
  'data-sources': 'Live connectivity, licensing, and availability audit across all 10 external sources.',
  settings: 'Bengaluru geography lock, congestion alert thresholds, and external API configuration.',
  users: 'Role-based access control across 4 roles and security audit log history.',
};

export function OperationsPages({ page, mode, user, onOpenAuth }: OperationsPagesProps) {
  const [data, setData] = useState<any>(null);
  const [loadedPage, setLoadedPage] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [predForm, setPredForm] = useState({
    area_name: 'Indiranagar',
    road_name: '100 Feet Road',
    target_date: '2026-12-26',
    weather_conditions: 'Clear',
    roadwork_activity: false,
  });
  const [predResult, setPredResult] = useState<any>(null);
  const [predHistory, setPredHistory] = useState<any[]>([]);

  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadPreview, setUploadPreview] = useState<any>(null);
  const [uploadMeta, setUploadMeta] = useState({
    dataset_name: 'Bengaluru OpenCity Upload',
    target_type: 'accidents',
    publisher: 'Bengaluru Traffic Police / OpenCity',
  });
  const [colMapping, setColMapping] = useState<Record<string, string>>({});

  const [reportCfg, setReportCfg] = useState({ report_type: 'daily_traffic', fmt: 'pdf', area: '' });
  const [powerbiView, setPowerbiView] = useState('vw_powerbi_congestion_summary');
  const [powerbiRows, setPowerbiRows] = useState<any[]>([]);

  const [tomtomKey, setTomtomKey] = useState('');
  const [thresholds, setThresholds] = useState({ moderate_min: 35, heavy_min: 65, severe_min: 85 });

  const [newUser, setNewUser] = useState({
    username: '',
    email: '',
    full_name: '',
    password: '',
    role_name: 'DATA ANALYST',
  });
  const [auditLogs, setAuditLogs] = useState<any[]>([]);

  const [incFilter, setIncFilter] = useState({ q: '', status: '', severity: '' });

  const load = async () => {
    setLoading(true);
    setData(null);
    setErrorMsg(null);
    try {
      if (page === 'predictions') {
        const [locs, hist] = await Promise.all([
          apiFetch('/api/cities/locations'),
          apiFetch('/api/predictions/history'),
        ]);
        setData({ locations: locs });
        setPredHistory(hist);
      } else if (page === 'models') {
        setData(await apiFetch('/api/models'));
      } else if (page === 'incidents') {
        const qs = new URLSearchParams({ mode });
        if (incFilter.q) qs.set('q', incFilter.q);
        if (incFilter.status) qs.set('status', incFilter.status);
        if (incFilter.severity) qs.set('severity', incFilter.severity);
        setData(await apiFetch(`/api/incidents?${qs.toString()}`));
      } else if (page === 'reports') {
        const types = await apiFetch('/api/reports/types');
        setData(types);
        const pb = await apiFetch(`/api/reports/powerbi/${powerbiView}?limit=15`);
        setPowerbiRows(pb.rows || []);
      } else if (page === 'datasets') {
        setData(await apiFetch('/api/datasets'));
      } else if (page === 'data-sources') {
        setData(await apiFetch('/api/data-sources'));
      } else if (page === 'settings') {
        const s = await apiFetch('/api/settings');
        setData(s);
        const ct = s.settings?.find((x: any) => x.key === 'congestion_thresholds');
        if (ct?.value) setThresholds(ct.value);
      } else if (page === 'users') {
        if (!getStoredToken()) {
          setData(null);
          setLoadedPage(page);
          setLoading(false);
          return;
        }
        const [users, logs] = await Promise.all([
          apiFetch('/api/auth/users'),
          apiFetch('/api/auth/audit-logs?limit=50'),
        ]);
        setData(users);
        setAuditLogs(logs);
      }
      setLoadedPage(page);
    } catch (e: any) {
      setErrorMsg(e.message);
      setLoadedPage(page);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [page, mode, user?.username]);

  const requireAuthAction = async (fn: () => Promise<void>) => {
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await fn();
    } catch (e: any) {
      if (String(e.message).includes('Authentication') || String(e.message).includes('401')) {
        onOpenAuth();
      }
      setErrorMsg(e.message);
    }
  };

  const handlePredict = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const res = await apiFetch('/api/predictions', {
        method: 'POST',
        body: JSON.stringify(predForm),
      });
      setPredResult(res);
      setPredHistory(await apiFetch('/api/predictions/history'));
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  };

  const handlePreviewFile = async () => {
    if (!uploadFile) return;
    await requireAuthAction(async () => {
      const fd = new FormData();
      fd.append('file', uploadFile);
      const res = await apiFetch('/api/datasets/preview', { method: 'POST', body: fd });
      setUploadPreview(res);
      setStatusMsg(`Profiled ${res.filename}: ${res.profile.row_count} rows, ${res.profile.columns.length} columns.`);
    });
  };

  const handleCommitUpload = async () => {
    if (!uploadFile) return;
    await requireAuthAction(async () => {
      const fd = new FormData();
      fd.append('file', uploadFile);
      fd.append('dataset_name', uploadMeta.dataset_name);
      fd.append('target_type', uploadMeta.target_type);
      fd.append('publisher', uploadMeta.publisher);
      fd.append('column_mapping_json', JSON.stringify(colMapping));
      const res = await apiFetch('/api/datasets/upload', { method: 'POST', body: fd });
      setStatusMsg(`Imported ${res.records_cleaned} records (quality ${res.quality_score}%).`);
      setUploadPreview(null);
      await load();
    });
  };

  const handleDownloadReport = async () => {
    const qs = new URLSearchParams({
      report_type: reportCfg.report_type,
      fmt: reportCfg.fmt,
    });
    if (reportCfg.area) qs.set('area', reportCfg.area);
    const resp = await fetch(`/api/reports/download?${qs.toString()}`);
    if (!resp.ok) {
      setErrorMsg(`Report download failed: HTTP ${resp.status}`);
      return;
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `nagarax_${reportCfg.report_type}.${reportCfg.fmt}`;
    a.click();
    URL.revokeObjectURL(url);
    setStatusMsg(`Generated and downloaded ${reportCfg.report_type}.${reportCfg.fmt}`);
  };

  return (
    <div className="max-w-[1600px] mx-auto p-4 lg:p-6 space-y-5">
      <div className="mobility-card p-4 lg:p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#2563EB]">
            NagaraX Operations &amp; Intelligence
          </div>
          <h2 className="text-xl font-bold text-[#172033] capitalize mt-0.5">
            {page.replace('-', ' ')}
          </h2>
          <p className="text-xs text-[#64748B] mt-0.5">{OP_DESCRIPTIONS[page]}</p>
        </div>
        <button
          onClick={load}
          className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] text-xs font-semibold text-[#172033] hover:border-[#2563EB] hover:text-[#2563EB] cursor-pointer transition"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      {statusMsg && (
        <div className="p-3.5 rounded-xl bg-[#F0FDF4] border border-[#BBF7D0] text-xs font-medium text-[#16A34A]">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-[#FEF2F2] border border-[#FECACA] text-xs font-medium text-[#EF4444]">
          {errorMsg}
        </div>
      )}

      {loading && (
        <div className="mobility-card p-8 text-center text-sm text-[#64748B]">
          Loading {page.replace('-', ' ')}...
        </div>
      )}

      {/* TRAFFIC PREDICTION */}
      {page === 'predictions' && loadedPage === 'predictions' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <form onSubmit={handlePredict} className="mobility-card p-5 space-y-4 text-xs">
            <div className="flex items-center gap-2 text-[#172033] text-sm font-semibold">
              <Brain className="w-4 h-4 text-[#2563EB]" /> Run Bengaluru Corridor Prediction
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block font-medium text-[#64748B] mb-1">Bengaluru Area</label>
                <select
                  value={predForm.area_name}
                  onChange={(e) => setPredForm({ ...predForm, area_name: e.target.value })}
                  className="w-full p-2.5 mobility-input text-xs"
                >
                  {['Indiranagar', 'Koramangala', 'Whitefield', 'Electronic City', 'MG Road', 'Hebbal', 'Jayanagar', 'Yeshwanthpur'].map((a) => (
                    <option key={a} value={a}>{a}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block font-medium text-[#64748B] mb-1">Road / Intersection</label>
                <select
                  value={predForm.road_name}
                  onChange={(e) => setPredForm({ ...predForm, road_name: e.target.value })}
                  className="w-full p-2.5 mobility-input text-xs"
                >
                  {[
                    '100 Feet Road', 'Silk Board Junction', 'Marathahalli Bridge', 'Hebbal Flyover',
                    'Hosur Road', 'ITPL Main Road', 'CMH Road', 'Trinity Circle', 'Anil Kumble Circle',
                    'Sony World Junction', 'Ballari Road', 'Sarjapur Road', 'Tumkur Road', 'Yeshwanthpur Circle',
                    'Jayanagar 4th Block', 'South End Circle',
                  ].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block font-medium text-[#64748B] mb-1">Target Date</label>
                <input
                  type="date"
                  value={predForm.target_date}
                  onChange={(e) => setPredForm({ ...predForm, target_date: e.target.value })}
                  className="w-full p-2.5 mobility-input text-xs"
                />
              </div>
              <div>
                <label className="block font-medium text-[#64748B] mb-1">Weather Condition</label>
                <select
                  value={predForm.weather_conditions}
                  onChange={(e) => setPredForm({ ...predForm, weather_conditions: e.target.value })}
                  className="w-full p-2.5 mobility-input text-xs"
                >
                  {['Clear', 'Overcast', 'Rain', 'Fog', 'Windy'].map((w) => (
                    <option key={w} value={w}>{w}</option>
                  ))}
                </select>
              </div>
            </div>
            <label className="flex items-center gap-2 cursor-pointer text-[#172033] font-medium">
              <input
                type="checkbox"
                checked={predForm.roadwork_activity}
                onChange={(e) => setPredForm({ ...predForm, roadwork_activity: e.target.checked })}
                className="accent-[#2563EB]"
              />
              <span>Active Roadwork / Construction Zone</span>
            </label>
            <button
              type="submit"
              data-testid="run-prediction-btn"
              className="w-full py-2.5 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold cursor-pointer transition shadow-xs"
            >
              Generate ML Prediction
            </button>
          </form>

          <div className="mobility-card p-5 text-xs space-y-3.5">
            <div className="text-sm font-semibold text-[#172033]">
              Prediction Output &amp; Confidence
            </div>
            {predResult ? (
              <div className="space-y-3">
                <div className="grid grid-cols-2 gap-3">
                  <div className="p-3.5 rounded-xl bg-[#F0FDF4] border border-[#BBF7D0]">
                    <div className="text-[#64748B] font-medium">Predicted Volume</div>
                    <div className="font-mono-num text-xl font-bold text-[#16A34A] mt-0.5">
                      {predResult.predicted_traffic_volume.toLocaleString()}
                    </div>
                    <div className="text-[11px] text-[#64748B] mt-1">
                      95% CI: {predResult.volume_confidence_interval_95[0].toLocaleString()} – {predResult.volume_confidence_interval_95[1].toLocaleString()}
                    </div>
                  </div>
                  <div className="p-3.5 rounded-xl bg-[#FFFBEB] border border-[#FDE68A]">
                    <div className="text-[#64748B] font-medium">Congestion Category</div>
                    <div className="font-mono-num text-xl font-bold text-[#D97706] mt-0.5">
                      {predResult.predicted_congestion_category}
                    </div>
                    <div className="text-[11px] text-[#64748B] mt-1">
                      Confidence: {((predResult.congestion_confidence || 0) * 100).toFixed(1)}%
                    </div>
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0]">
                  <div>
                    <span className="text-[#64748B]">Incident Proxy Class:</span>{' '}
                    <span className="font-semibold text-[#172033]">{predResult.incident_severity_proxy}</span>{' '}
                    ({((predResult.incident_proxy_confidence || 0) * 100).toFixed(1)}%)
                  </div>
                  <div className="text-[11px] text-[#64748B] mt-1">{predResult.disclaimer}</div>
                </div>
              </div>
            ) : (
              <div className="p-4 rounded-xl bg-[#F5F7FA] text-[#64748B]">
                Submit a corridor scenario to compute Joblib ML predictions.
              </div>
            )}

            <div className="pt-3 border-t border-[#E5EAF0]">
              <div className="font-semibold text-[#172033] mb-2">Recent Predictions ({predHistory.length})</div>
              <div className="max-h-40 overflow-y-auto space-y-1.5">
                {predHistory.slice(0, 6).map((h) => (
                  <div key={h.id} className="flex justify-between p-2 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] text-[11px]">
                    <span className="font-medium text-[#172033]">{h.road_name} ({h.target_date})</span>
                    <span className="font-mono-num font-semibold text-[#2563EB]">{h.predicted_value}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODEL PERFORMANCE */}
      {page === 'models' && loadedPage === 'models' && (
        <>
          <div className="flex justify-end">
            <button
              data-testid="retrain-models-btn"
              onClick={() =>
                requireAuthAction(async () => {
                  setStatusMsg('Training all 4 ML model families (chronological splits)...');
                  await apiFetch('/api/models/train', { method: 'POST' });
                  setStatusMsg('All 4 ML model families trained and saved via Joblib.');
                  await load();
                })
              }
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold text-xs cursor-pointer shadow-xs transition"
            >
              <Play className="w-3.5 h-3.5" /> Train / Retrain All 4 ML Models
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(data?.models || []).map((m: any) => (
              <div key={m.id} className="mobility-card p-4 text-xs space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wide text-[#2563EB]">{m.task_name}</div>
                    <div className="text-base font-bold text-[#172033] flex items-center gap-1.5 mt-0.5">
                      <Cpu className="w-4 h-4 text-[#0D9488]" /> {m.algorithm}
                    </div>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                      m.is_active ? 'bg-[#F0FDF4] text-[#16A34A]' : 'bg-[#F0F4F8] text-[#64748B]'
                    }`}
                  >
                    {m.is_active ? 'ACTIVE' : 'BENCHMARK'} • {m.version}
                  </span>
                </div>
                <div className="text-[11px] text-[#64748B]">
                  Split: {m.split_strategy} | Train: {m.train_rows} | Test: {m.test_rows}
                </div>
                <div className="flex flex-wrap gap-2">
                  {m.metrics.map((met: any) => (
                    <div key={met.name} className="px-2.5 py-1 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0]">
                      <span className="text-[#64748B]">{met.name}: </span>
                      <span className="font-mono-num font-bold text-[#2563EB]">{met.value}</span>
                    </div>
                  ))}
                </div>
                {m.notes && <div className="text-[11px] text-[#64748B]">{m.notes}</div>}
              </div>
            ))}
          </div>
        </>
      )}

      {/* INCIDENT MANAGEMENT */}
      {page === 'incidents' && loadedPage === 'incidents' && (
        <>
          <div className="mobility-card p-4 flex flex-wrap gap-2.5 text-xs">
            <input
              type="text"
              value={incFilter.q}
              onChange={(e) => setIncFilter({ ...incFilter, q: e.target.value })}
              placeholder="Search location or event..."
              className="px-3 py-2 mobility-input text-xs w-60"
            />
            <select
              value={incFilter.status}
              onChange={(e) => setIncFilter({ ...incFilter, status: e.target.value })}
              className="px-3 py-2 mobility-input text-xs"
            >
              <option value="">All Status</option>
              <option value="HISTORICAL">HISTORICAL</option>
              <option value="ACKNOWLEDGED">ACKNOWLEDGED</option>
              <option value="RESOLVED">RESOLVED</option>
            </select>
            <button onClick={load} className="px-4 py-2 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold cursor-pointer">
              Filter
            </button>
          </div>
          <div className="mobility-card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
                  <tr>
                    <th className="px-4 py-2.5">Event</th>
                    <th className="px-4 py-2.5">Title</th>
                    <th className="px-4 py-2.5">Location</th>
                    <th className="px-4 py-2.5">Time</th>
                    <th className="px-4 py-2.5">Severity</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Source</th>
                    <th className="px-4 py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EAF0]">
                  {(data?.items || []).map((inc: any) => (
                    <tr key={inc.id} className="hover:bg-[#F5F7FA]">
                      <td className="px-4 py-2.5 font-semibold text-[#172033]">{inc.event_type}</td>
                      <td className="px-4 py-2.5 text-[#172033]">{inc.title}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">{inc.location}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#64748B]">{inc.occurred_at?.slice(0, 16)}</td>
                      <td className="px-4 py-2.5 font-bold text-[#EF4444]">{inc.severity}</td>
                      <td className="px-4 py-2.5">
                        <span className="px-2 py-0.5 rounded-full bg-[#EFF6FF] text-[#2563EB] font-semibold text-[11px]">
                          {inc.status}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 text-[#64748B]">{inc.source}</td>
                      <td className="px-4 py-2.5 text-right space-x-1.5">
                        {inc.id < 900000 && (
                          <>
                            <button
                              onClick={() =>
                                requireAuthAction(async () => {
                                  await apiFetch(`/api/incidents/${inc.id}/acknowledge`, {
                                    method: 'POST',
                                    body: JSON.stringify({}),
                                  });
                                  await load();
                                })
                              }
                              className="px-2.5 py-1 rounded-lg bg-[#FFFBEB] text-[#D97706] font-semibold cursor-pointer hover:bg-[#FEF3C7]"
                            >
                              Ack
                            </button>
                            <button
                              onClick={() =>
                                requireAuthAction(async () => {
                                  await apiFetch(`/api/incidents/${inc.id}/resolve`, {
                                    method: 'POST',
                                    body: JSON.stringify({}),
                                  });
                                  await load();
                                })
                              }
                              className="px-2.5 py-1 rounded-lg bg-[#F0FDF4] text-[#16A34A] font-semibold cursor-pointer hover:bg-[#DCFCE7]"
                            >
                              Resolve
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* REPORTS & POWER BI */}
      {page === 'reports' && loadedPage === 'reports' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="mobility-card p-5 space-y-4 text-xs">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
              <FileSpreadsheet className="w-4 h-4 text-[#2563EB]" /> Generate Traffic Intelligence Reports
            </div>
            <div>
              <label className="block font-medium text-[#64748B] mb-1">Report Type</label>
              <select
                value={reportCfg.report_type}
                onChange={(e) => setReportCfg({ ...reportCfg, report_type: e.target.value })}
                className="w-full p-2.5 mobility-input text-xs"
              >
                {(data?.report_types || []).map((rt: any) => (
                  <option key={rt.id} value={rt.id}>{rt.name}</option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-medium text-[#64748B] mb-1">Export Format</label>
                <select
                  value={reportCfg.fmt}
                  onChange={(e) => setReportCfg({ ...reportCfg, fmt: e.target.value })}
                  className="w-full p-2.5 mobility-input text-xs"
                >
                  <option value="pdf">PDF (With Embedded Chart)</option>
                  <option value="xlsx">Excel (.xlsx)</option>
                  <option value="csv">CSV</option>
                </select>
              </div>
              <div>
                <label className="block font-medium text-[#64748B] mb-1">Optional Area Filter</label>
                <input
                  type="text"
                  value={reportCfg.area}
                  onChange={(e) => setReportCfg({ ...reportCfg, area: e.target.value })}
                  placeholder="All Bengaluru"
                  className="w-full p-2.5 mobility-input text-xs"
                />
              </div>
            </div>
            <button
              onClick={handleDownloadReport}
              data-testid="download-report-btn"
              className="w-full py-2.5 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold flex items-center justify-center gap-2 cursor-pointer transition shadow-xs"
            >
              <Download className="w-4 h-4" /> Generate &amp; Download Report
            </button>
          </div>

          <div className="mobility-card p-5 space-y-3.5 text-xs">
            <div className="text-sm font-semibold text-[#172033]">
              Power BI Analytical SQL Views
            </div>
            <div className="flex gap-2">
              <select
                value={powerbiView}
                onChange={async (e) => {
                  const v = e.target.value;
                  setPowerbiView(v);
                  const pb = await apiFetch(`/api/reports/powerbi/${v}?limit=15`);
                  setPowerbiRows(pb.rows || []);
                }}
                className="flex-1 p-2.5 mobility-input text-xs"
              >
                {(data?.powerbi_views || []).map((v: string) => (
                  <option key={v} value={v}>{v}</option>
                ))}
              </select>
              <a
                href={`/api/reports/powerbi/${powerbiView}?fmt=csv&limit=5000`}
                className="px-3.5 py-2.5 rounded-xl bg-[#EFF6FF] border border-[#BFDBFE] text-[#2563EB] font-semibold hover:bg-[#DBEAFE] transition"
              >
                Export CSV
              </a>
            </div>
            <div className="overflow-x-auto max-h-60 border border-[#E5EAF0] rounded-xl">
              {powerbiRows.length > 0 ? (
                <table className="w-full text-[11px] text-left">
                  <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
                    <tr>
                      {Object.keys(powerbiRows[0]).slice(0, 6).map((col) => (
                        <th key={col} className="p-2">{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E5EAF0]">
                    {powerbiRows.slice(0, 8).map((row, idx) => (
                      <tr key={idx} className="hover:bg-[#F5F7FA]">
                        {Object.keys(powerbiRows[0]).slice(0, 6).map((col) => (
                          <td key={col} className="p-2 truncate max-w-[140px] text-[#172033]">{String(row[col] ?? '')}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div className="text-[#64748B] py-6 text-center">No rows in this SQL view yet.</div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* DATASET MANAGEMENT */}
      {page === 'datasets' && loadedPage === 'datasets' && (
        <div className="space-y-5">
          <div className="mobility-card p-4 flex flex-wrap gap-2.5 text-xs">
            <button
              onClick={() =>
                requireAuthAction(async () => {
                  const res = await apiFetch('/api/datasets/sync/kaggle', { method: 'POST' });
                  setStatusMsg(`Kaggle synced: ${res.records_cleaned} cleaned rows (${res.date_range.join(' to ')}).`);
                  await load();
                })
              }
              className="px-3.5 py-2 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold cursor-pointer transition"
            >
              Sync Kaggle Traffic Pulse
            </button>
            <button
              onClick={() =>
                requireAuthAction(async () => {
                  const res = await apiFetch('/api/datasets/sync/osm', { method: 'POST' });
                  setStatusMsg(`OSM synced: ${res.osm.roads_imported} roads, ${res.osm.signals_imported} signals.`);
                  await load();
                })
              }
              className="px-3.5 py-2 rounded-xl bg-[#F0FDFA] border border-[#99F6E4] text-[#0D9488] font-semibold cursor-pointer hover:bg-[#CCFBF1] transition"
            >
              Sync OpenStreetMap Bengaluru
            </button>
            <button
              onClick={() =>
                requireAuthAction(async () => {
                  const res = await apiFetch('/api/datasets/sync/weather', { method: 'POST' });
                  setStatusMsg(`Open-Meteo synced (${res.total_weather_records} total weather rows).`);
                  await load();
                })
              }
              className="px-3.5 py-2 rounded-xl bg-[#EFF6FF] border border-[#BFDBFE] text-[#2563EB] font-semibold cursor-pointer hover:bg-[#DBEAFE] transition"
            >
              Sync Open-Meteo Weather
            </button>
          </div>

          <div className="mobility-card overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#E5EAF0]">
              <h3 className="text-sm font-semibold text-[#172033]">
                Central Dataset Registry (RAW / CLEANED / ANALYTICAL)
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
                  <tr>
                    <th className="px-4 py-2.5">Dataset</th>
                    <th className="px-4 py-2.5">Platform / Publisher</th>
                    <th className="px-4 py-2.5">Format</th>
                    <th className="px-4 py-2.5">Records</th>
                    <th className="px-4 py-2.5">Data Period</th>
                    <th className="px-4 py-2.5">Quality</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EAF0]">
                  {(data?.datasets || []).map((d: any) => (
                    <tr key={d.id} className="hover:bg-[#F5F7FA]">
                      <td className="px-4 py-2.5 font-semibold text-[#172033]">{d.name}</td>
                      <td className="px-4 py-2.5 text-[#64748B]">{d.source_platform} • {d.publisher}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#172033]">{d.file_format}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#16A34A] font-bold">{d.record_count.toLocaleString()}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#172033]">{d.data_period}</td>
                      <td className="px-4 py-2.5 font-mono-num text-[#2563EB] font-medium">{d.data_quality_score ? `${d.data_quality_score}%` : '--'}</td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                            d.import_status === 'IMPORTED'
                              ? 'bg-[#F0FDF4] text-[#16A34A]'
                              : 'bg-[#FEF2F2] text-[#EF4444]'
                          }`}
                        >
                          {d.import_status}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 text-[11px] text-[#64748B] max-w-xs">{d.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="mobility-card p-5 space-y-3.5 text-xs">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
              <Upload className="w-4 h-4 text-[#2563EB]" /> Manual Upload &amp; Profiling (CSV, Excel, GeoJSON, KML, PDF)
            </div>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <input
                type="file"
                accept=".csv,.xlsx,.xls,.geojson,.json,.kml,.pdf"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="p-2 mobility-input text-xs"
              />
              <input
                type="text"
                value={uploadMeta.dataset_name}
                onChange={(e) => setUploadMeta({ ...uploadMeta, dataset_name: e.target.value })}
                placeholder="Dataset Name"
                className="p-2.5 mobility-input text-xs"
              />
              <select
                value={uploadMeta.target_type}
                onChange={(e) => setUploadMeta({ ...uploadMeta, target_type: e.target.value })}
                className="p-2.5 mobility-input text-xs"
              >
                <option value="accidents">Road Crashes / Accidents</option>
                <option value="violations">Traffic Violations</option>
                <option value="signals">Traffic Signal Data</option>
                <option value="safety_report">Road Safety PDF Report</option>
              </select>
              <button
                onClick={handlePreviewFile}
                disabled={!uploadFile}
                className="px-3.5 py-2.5 rounded-xl bg-[#EFF6FF] border border-[#BFDBFE] text-[#2563EB] font-semibold cursor-pointer disabled:opacity-40"
              >
                1. Preview &amp; Profile
              </button>
            </div>

            {uploadPreview && (
              <div className="p-4 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] space-y-3">
                <div className="text-[#16A34A] font-semibold">
                  Profile: {uploadPreview.profile.row_count} rows, {uploadPreview.profile.duplicate_rows} duplicates, {uploadPreview.profile.invalid_coordinates} out-of-bounds coordinates
                </div>
                <div className="flex flex-wrap gap-2">
                  {['area', 'location', 'latitude', 'longitude', 'date', 'severity', 'violation_category', 'count'].map((stdKey) => (
                    <div key={stdKey} className="flex items-center gap-1.5 bg-white border border-[#E5EAF0] px-2.5 py-1.5 rounded-lg">
                      <span className="text-[#2563EB] font-medium">{stdKey} &larr;</span>
                      <select
                        value={colMapping[stdKey] || ''}
                        onChange={(e) => setColMapping({ ...colMapping, [stdKey]: e.target.value })}
                        className="bg-[#F5F7FA] text-[#172033] text-[11px] p-1 rounded border border-[#E5EAF0]"
                      >
                        <option value="">(auto)</option>
                        {uploadPreview.profile.columns.map((c: string) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    </div>
                  ))}
                </div>
                <button
                  onClick={handleCommitUpload}
                  className="px-4 py-2 rounded-xl bg-[#16A34A] hover:bg-[#15803D] text-white font-semibold cursor-pointer"
                >
                  2. Validate &amp; Import Into Database
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* DATA SOURCES */}
      {page === 'data-sources' && loadedPage === 'data-sources' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {(Array.isArray(data) ? data : []).map((s: any) => (
            <div key={s.source_key} className="mobility-card p-4 text-xs space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="font-semibold text-sm text-[#172033]">{s.display_name}</div>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                    s.status === 'CONNECTED'
                      ? 'bg-[#F0FDF4] text-[#16A34A]'
                      : s.status === 'BLOCKED'
                      ? 'bg-[#FEF2F2] text-[#EF4444]'
                      : s.status === 'NOT_CONFIGURED'
                      ? 'bg-[#FFFBEB] text-[#D97706]'
                      : 'bg-[#EFF6FF] text-[#2563EB]'
                  }`}
                >
                  {s.status}
                </span>
              </div>
              <div className="text-[#64748B]">
                {s.platform} • {s.source_type} • License: {s.license_info}
              </div>
              <div className="text-[#172033] bg-[#F5F7FA] p-2.5 rounded-xl border border-[#E5EAF0]">
                {s.status_reason}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* SYSTEM SETTINGS */}
      {page === 'settings' && loadedPage === 'settings' && data && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 text-xs">
          <div className="mobility-card p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
              <Database className="w-4 h-4 text-[#2563EB]" /> Database &amp; Bengaluru Geography Lock
            </div>
            <div className="p-3.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] space-y-1.5">
              <div>
                <span className="text-[#64748B]">Engine:</span>{' '}
                <span className="text-[#16A34A] font-semibold">{data.database_health?.mode}</span>
              </div>
              <div>
                <span className="text-[#64748B]">Timezone:</span>{' '}
                <span className="text-[#172033] font-medium">{data.timezone}</span>
              </div>
              <div className="flex items-center gap-1.5 text-[#2563EB] font-medium">
                <Lock className="w-3.5 h-3.5" /> Locked Default City: Bengaluru, Karnataka, India (12.9716, 77.5946)
              </div>
            </div>

            <div className="space-y-2.5">
              <div className="font-semibold text-[#172033]">Congestion Score Thresholds</div>
              <div className="grid grid-cols-3 gap-2.5">
                <input
                  type="number"
                  value={thresholds.moderate_min}
                  onChange={(e) => setThresholds({ ...thresholds, moderate_min: Number(e.target.value) })}
                  className="p-2.5 mobility-input font-mono-num"
                />
                <input
                  type="number"
                  value={thresholds.heavy_min}
                  onChange={(e) => setThresholds({ ...thresholds, heavy_min: Number(e.target.value) })}
                  className="p-2.5 mobility-input font-mono-num"
                />
                <input
                  type="number"
                  value={thresholds.severe_min}
                  onChange={(e) => setThresholds({ ...thresholds, severe_min: Number(e.target.value) })}
                  className="p-2.5 mobility-input font-mono-num"
                />
              </div>
              <button
                onClick={() =>
                  requireAuthAction(async () => {
                    await apiFetch('/api/settings', {
                      method: 'PUT',
                      body: JSON.stringify({ setting_key: 'congestion_thresholds', setting_value: thresholds }),
                    });
                    setStatusMsg('Updated congestion thresholds.');
                  })
                }
                className="px-4 py-2 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-semibold cursor-pointer"
              >
                Save Thresholds
              </button>
            </div>
          </div>

          <div className="mobility-card p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
              <Key className="w-4 h-4 text-[#0D9488]" /> TomTom Developer Live API Configuration
            </div>
            <p className="text-[#64748B]">
              Enter a valid TomTom Developer API key to activate Live Traffic Flow comparison in LIVE DATA mode. Keys are never exposed in frontend source code.
            </p>
            <input
              type="password"
              value={tomtomKey}
              onChange={(e) => setTomtomKey(e.target.value)}
              placeholder="Paste TomTom API Key..."
              className="w-full p-2.5 mobility-input text-xs"
            />
            <button
              onClick={() =>
                requireAuthAction(async () => {
                  await apiFetch('/api/settings', {
                    method: 'PUT',
                    body: JSON.stringify({ setting_key: 'tomtom_config', setting_value: { api_key: tomtomKey } }),
                  });
                  setTomtomKey('');
                  setStatusMsg('TomTom API key saved.');
                  await load();
                })
              }
              className="px-4 py-2.5 rounded-xl bg-[#0D9488] hover:bg-[#0F766E] text-white font-semibold cursor-pointer"
            >
              Configure TomTom Integration
            </button>
          </div>
        </div>
      )}

      {/* USER MANAGEMENT */}
      {page === 'users' && loadedPage === 'users' && (
        <>
          {!user ? (
            <div className="mobility-card p-8 text-center space-y-3">
              <ShieldCheck className="w-9 h-9 text-[#2563EB] mx-auto" />
              <div className="text-sm font-medium text-[#172033]">
                Sign in as ADMINISTRATOR or TRAFFIC MANAGER to manage users and view audit logs.
              </div>
              <button
                onClick={onOpenAuth}
                className="px-4 py-2 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-semibold cursor-pointer"
              >
                Open Sign-In
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 text-xs">
              <div className="mobility-card p-5 space-y-3.5">
                <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
                  <UsersIcon className="w-4 h-4 text-[#2563EB]" /> Users &amp; Role-Based Access Control
                </div>
                <div className="space-y-2">
                  {(Array.isArray(data) ? data : []).map((u: any) => (
                    <div key={u.id} className="flex items-center justify-between p-3 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0]">
                      <div>
                        <div className="font-semibold text-[#172033]">{u.full_name} ({u.username})</div>
                        <div className="text-[#64748B]">{u.email}</div>
                      </div>
                      <span className="px-2.5 py-0.5 rounded-full bg-[#EFF6FF] text-[#2563EB] font-semibold">{u.role}</span>
                    </div>
                  ))}
                </div>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    requireAuthAction(async () => {
                      await apiFetch('/api/auth/users', { method: 'POST', body: JSON.stringify(newUser) });
                      setStatusMsg(`Created user ${newUser.username}`);
                      setNewUser({ username: '', email: '', full_name: '', password: '', role_name: 'DATA ANALYST' });
                      await load();
                    });
                  }}
                  className="pt-3 border-t border-[#E5EAF0] space-y-2.5"
                >
                  <div className="font-semibold text-[#172033] flex items-center gap-1"><Plus className="w-3.5 h-3.5 text-[#2563EB]" /> Create Operator Account</div>
                  <div className="grid grid-cols-2 gap-2">
                    <input required placeholder="Username" value={newUser.username} onChange={(e) => setNewUser({ ...newUser, username: e.target.value })} className="p-2 mobility-input" />
                    <input required type="email" placeholder="Email" value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} className="p-2 mobility-input" />
                    <input required placeholder="Full Name" value={newUser.full_name} onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })} className="p-2 mobility-input" />
                    <input required type="password" placeholder="Password" value={newUser.password} onChange={(e) => setNewUser({ ...newUser, password: e.target.value })} className="p-2 mobility-input" />
                  </div>
                  <select value={newUser.role_name} onChange={(e) => setNewUser({ ...newUser, role_name: e.target.value })} className="w-full p-2 mobility-input">
                    <option>ADMINISTRATOR</option>
                    <option>TRAFFIC MANAGER</option>
                    <option>DATA ANALYST</option>
                    <option>OPERATIONS STAFF</option>
                  </select>
                  <button type="submit" className="px-4 py-2 rounded-xl bg-[#16A34A] hover:bg-[#15803D] text-white font-semibold cursor-pointer">
                    Create User
                  </button>
                </form>
              </div>

              <div className="mobility-card p-5 space-y-3">
                <div className="text-sm font-semibold text-[#172033]">Security Audit Logs</div>
                <div className="max-h-96 overflow-y-auto space-y-2">
                  {auditLogs.map((l) => (
                    <div key={l.id} className="p-2.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] flex justify-between gap-2">
                      <div>
                        <span className="font-semibold text-[#2563EB]">{l.action}</span>{' '}
                        <span className="text-[#172033]">by {l.username}</span>{' '}
                        <span className="text-[#64748B]">({l.resource})</span>
                      </div>
                      <span className="font-mono-num text-[10px] text-[#64748B]">{l.created_at?.slice(0, 19)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
