import { useMemo, useState } from 'react';
import { CheckCircle2, Eye, Search, ShieldCheck } from 'lucide-react';
import { apiFetch } from '../lib/api';
import type { AlarmItem, OperatingMode, UserProfile } from '../types/api';

interface AlarmPanelProps {
  alarms: AlarmItem[];
  mode: OperatingMode;
  user: UserProfile | null;
  onSelectAlarm: (alarm: AlarmItem) => void;
  onRefresh: () => void;
}

export function AlarmPanel({
  alarms,
  mode,
  user,
  onSelectAlarm,
  onRefresh,
}: AlarmPanelProps) {
  const [query, setQuery] = useState('');
  const [severityFilter, setSeverityFilter] = useState<string>('ALL');
  const [busyId, setBusyId] = useState<number | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const filtered = useMemo(() => {
    return alarms.filter((a) => {
      if (severityFilter !== 'ALL' && a.severity !== severityFilter) return false;
      if (query.trim()) {
        const q = query.toLowerCase();
        return (
          a.event_type.toLowerCase().includes(q) ||
          a.location.toLowerCase().includes(q) ||
          a.title.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [alarms, query, severityFilter]);

  const handleAction = async (id: number, action: 'acknowledge' | 'resolve') => {
    if (!user) {
      setMsg('Sign in as Operations Staff / Manager / Admin to acknowledge or resolve alerts.');
      return;
    }
    setBusyId(id);
    setMsg(null);
    try {
      await apiFetch(`/api/incidents/${id}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ notes: `${action} via Real-Time Alarm Display` }),
      });
      onRefresh();
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="mobility-card overflow-hidden flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 bg-[#FFFFFF] border-b border-[#E5EAF0]">
        <div className="flex items-center gap-2.5">
          <h3 className="text-sm font-semibold text-[#172033]">
            REAL-TIME ALARM DISPLAY
          </h3>
          <span
            className={`text-[11px] px-2.5 py-0.5 rounded-full font-semibold ${
              mode === 'SIMULATION'
                ? 'bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE]'
                : 'bg-[#F0FDF4] text-[#0D9488] border border-[#CCFBF1]'
            }`}
          >
            {mode === 'SIMULATION' ? 'SIMULATION EVENTS' : 'HISTORICAL RECORDS'}
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0]">
            <Search className="w-3.5 h-3.5 text-[#64748B]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter location/event..."
              className="bg-transparent text-xs text-[#172033] placeholder-[#64748B] w-36 focus:outline-none"
            />
          </div>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="bg-[#F5F7FA] border border-[#E5EAF0] rounded-xl px-2.5 py-1.5 text-xs text-[#172033]"
          >
            <option value="ALL">All Severity</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
          </select>
        </div>
      </div>

      {msg && <div className="px-4 py-2 bg-[#FEF2F2] text-xs text-[#EF4444] border-b border-[#FECACA]">{msg}</div>}

      <div className="overflow-x-auto max-h-64 overflow-y-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead className="sticky top-0 bg-[#F0F4F8] text-[#64748B] font-semibold border-b border-[#E5EAF0]">
            <tr>
              <th className="px-4 py-2.5">Event</th>
              <th className="px-4 py-2.5">Time</th>
              <th className="px-4 py-2.5">Location</th>
              <th className="px-4 py-2.5">Severity</th>
              <th className="px-4 py-2.5">Source</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E5EAF0]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-[#64748B]">
                  {mode === 'LIVE'
                    ? 'No live traffic alerts (TomTom Live provider not configured).'
                    : 'No matching alarm records.'}
                </td>
              </tr>
            ) : (
              filtered.slice(0, 15).map((a) => (
                <tr
                  key={a.id}
                  onClick={() => onSelectAlarm(a)}
                  className="hover:bg-[#F5F7FA] cursor-pointer transition"
                >
                  <td className="px-4 py-2.5 font-medium text-[#172033] whitespace-nowrap">
                    {a.event_type}
                  </td>
                  <td className="px-4 py-2.5 font-mono-num text-[#64748B] whitespace-nowrap">
                    {a.occurred_at ? a.occurred_at.slice(0, 16).replace('T', ' ') : '--'}
                  </td>
                  <td className="px-4 py-2.5 text-[#172033] truncate max-w-[200px]">{a.location}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        a.severity === 'CRITICAL'
                          ? 'bg-[#FEF2F2] text-[#EF4444]'
                          : 'bg-[#FFFBEB] text-[#F59E0B]'
                      }`}
                    >
                      {a.severity}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-[#64748B] truncate max-w-[160px]">{a.source}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        a.is_historical
                          ? 'bg-[#EFF6FF] text-[#2563EB]'
                          : a.status === 'RESOLVED'
                          ? 'bg-[#F0FDF4] text-[#16A34A]'
                          : 'bg-[#ECFDF5] text-[#10B981]'
                      }`}
                    >
                      {a.is_historical && a.status === 'HISTORICAL' ? 'HISTORICAL' : a.status}
                    </span>
                  </td>
                  <td
                    className="px-4 py-2.5 text-right whitespace-nowrap"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <button
                      onClick={() => onSelectAlarm(a)}
                      title="Focus on map"
                      className="p-1.5 rounded-lg text-[#2563EB] hover:bg-[#EFF6FF] cursor-pointer"
                    >
                      <Eye className="w-3.5 h-3.5 inline" />
                    </button>
                    {a.id < 900000 && (
                      <>
                        <button
                          disabled={busyId === a.id}
                          onClick={() => handleAction(a.id, 'acknowledge')}
                          title="Acknowledge"
                          className="p-1.5 rounded-lg text-[#F59E0B] hover:bg-[#FFFBEB] cursor-pointer disabled:opacity-40"
                        >
                          <ShieldCheck className="w-3.5 h-3.5 inline" />
                        </button>
                        <button
                          disabled={busyId === a.id}
                          onClick={() => handleAction(a.id, 'resolve')}
                          title="Resolve"
                          className="p-1.5 rounded-lg text-[#16A34A] hover:bg-[#F0FDF4] cursor-pointer disabled:opacity-40"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5 inline" />
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
