import { useEffect, useState } from 'react';
import {
  Activity,
  Bell,
  ChevronRight,
  Database,
  Lock,
  LogIn,
  LogOut,
  MapPin,
  Menu,
  Settings,
  Shield,
} from 'lucide-react';
import { NAV_ITEMS } from './NavigationDrawer';
import type { OperatingMode, PageId, UserProfile } from '../types/api';

interface TopHeaderProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  mode: OperatingMode;
  onModeChange: (m: OperatingMode) => void;
  user: UserProfile | null;
  onOpenAuth: () => void;
  onLogout: () => void;
  dataSourceHealth?: string;
  systemStatus?: string;
  alarmCount?: number;
  menuOpen: boolean;
  onToggleMenu: () => void;
}

export function TopHeader({
  activePage,
  onNavigate,
  mode,
  onModeChange,
  user,
  onOpenAuth,
  onLogout,
  dataSourceHealth = 'Ready',
  systemStatus = 'HEALTHY',
  alarmCount = 0,
  onToggleMenu,
}: TopHeaderProps) {
  const [istTime, setIstTime] = useState<string>('');

  useEffect(() => {
    const updateClock = () => {
      const now = new Date();
      const fmt = new Intl.DateTimeFormat('en-IN', {
        timeZone: 'Asia/Kolkata',
        month: 'short',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
      }).format(now);
      setIstTime(`${fmt} IST`);
    };
    updateClock();
    const id = setInterval(updateClock, 1000);
    return () => clearInterval(id);
  }, []);

  const currentNav = NAV_ITEMS.find((n) => n.id === activePage);
  const pageTitle = currentNav?.label || 'Command Centre Overview';
  const pageGroup = currentNav?.group || 'Operations';

  return (
    <header className="sticky top-0 z-30 bg-[#FFFFFF] border-b border-[#E5EAF0] px-3 sm:px-4 xl:px-5 py-2 sm:py-0 sm:h-16 flex flex-wrap sm:flex-nowrap items-center justify-between gap-x-2 sm:gap-x-2.5 gap-y-2 shrink-0 select-none w-full overflow-x-clip">
      {/* Left: Mobile Menu Button + Breadcrumb & Page Title + Bengaluru Indicator */}
      <div className="order-1 flex items-center gap-2 min-w-0 flex-1">
        <button
          onClick={onToggleMenu}
          data-testid="nav-menu-toggle"
          aria-label="Toggle navigation menu"
          className="lg:hidden p-2 rounded-xl border border-[#E5EAF0] bg-[#F5F7FA] text-[#172033] hover:bg-[#F0F4F8] transition cursor-pointer shrink-0"
        >
          <Menu className="w-4 h-4" />
        </button>

        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5 text-[10px] sm:text-[11px] font-medium text-[#64748B] truncate">
            <span className="text-[#2563EB] font-semibold shrink-0">NagaraX</span>
            <ChevronRight className="w-3 h-3 text-[#94A3B8] hidden sm:inline shrink-0" />
            <span className="hidden sm:inline truncate">{pageGroup}</span>
          </div>
          <h1 className="text-xs sm:text-[15px] font-semibold text-[#172033] truncate leading-tight">
            {pageTitle}
          </h1>
        </div>

        <div
          title="Locked to Bengaluru, Karnataka, India"
          className="hidden xl:flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#F0F4F8] border border-[#E5EAF0] text-[11px] text-[#172033] shrink-0"
        >
          <MapPin className="w-3 h-3 text-[#0D9488]" />
          <span className="font-medium">BENGALURU</span>
          <Lock className="w-2.5 h-2.5 text-[#64748B]" />
        </div>
      </div>

      {/* Operating Mode Segmented Control (Row 2 full-width on mobile, inline on sm+) */}
      <div className="order-3 sm:order-2 w-full sm:w-auto flex items-center bg-[#F0F4F8] border border-[#E5EAF0] rounded-xl p-0.5 text-[11px] shrink-0">
        {(['HISTORICAL', 'LIVE', 'SIMULATION'] as OperatingMode[]).map((m) => {
          const active = mode === m;
          const activeCls =
            m === 'SIMULATION'
              ? 'bg-[#2563EB] text-white shadow-xs'
              : m === 'LIVE'
              ? 'bg-[#10B981] text-white shadow-xs'
              : 'bg-white text-[#2563EB] shadow-xs border border-[#E5EAF0]';
          return (
            <button
              key={m}
              onClick={() => onModeChange(m)}
              data-testid={`mode-btn-${m.toLowerCase()}`}
              className={`flex-1 sm:flex-none px-2 py-1 rounded-lg font-semibold transition cursor-pointer whitespace-nowrap text-center ${
                active ? activeCls : 'text-[#64748B] hover:text-[#172033]'
              }`}
            >
              {m === 'HISTORICAL' ? 'HISTORICAL' : m === 'LIVE' ? 'LIVE DATA' : 'SIMULATION'}
            </button>
          );
        })}
      </div>

      {/* Right Utility Controls */}
      <div className="order-2 sm:order-3 flex items-center gap-1.5 sm:gap-2 shrink-0">
        {/* System Health & Data Sources (Wide Desktop) */}
        <div className="hidden 2xl:flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] text-xs">
          <Activity className="w-3.5 h-3.5 text-[#16A34A]" />
          <span className="text-[#64748B]">SYS:</span>
          <span className="font-mono-num font-semibold text-[#16A34A]">{systemStatus}</span>
        </div>

        <button
          onClick={() => onNavigate('data-sources')}
          className="hidden 2xl:flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] hover:border-[#2563EB]/40 text-xs transition cursor-pointer"
          title="Data Source Health"
        >
          <Database className="w-3.5 h-3.5 text-[#0D9488]" />
          <span className="text-[#64748B]">Sources:</span>
          <span className="font-mono-num font-medium text-[#172033]">{dataSourceHealth}</span>
        </button>

        {/* IST Clock */}
        <div className="hidden xl:block font-mono-num text-[11px] font-medium text-[#64748B] px-2 py-1 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] whitespace-nowrap">
          {istTime}
        </div>

        {/* Notifications / Alarms Pill */}
        <button
          onClick={() => onNavigate('incidents')}
          className="relative flex items-center gap-1 px-2 py-1.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] hover:border-[#2563EB]/40 text-xs text-[#172033] transition cursor-pointer shrink-0"
          title="Alerts & Incident Management"
        >
          <Bell className="w-3.5 h-3.5 text-[#64748B]" />
          <span className="font-mono-num font-semibold text-[#172033]">{alarmCount}</span>
        </button>

        {/* Auth / Profile */}
        {user ? (
          <div className="flex items-center gap-1 shrink-0">
            <button
              onClick={onOpenAuth}
              className="flex items-center gap-1 px-2 py-1 rounded-xl bg-[#EFF6FF] border border-[#BFDBFE] text-xs text-[#172033] hover:border-[#2563EB] cursor-pointer"
              title={`${user.full_name} (${user.role})`}
            >
              <Shield className="w-3.5 h-3.5 text-[#2563EB] shrink-0" />
              <span className="max-w-[68px] sm:max-w-[90px] truncate font-semibold">{user.username}</span>
              <span className="hidden 2xl:inline text-[10px] px-1.5 py-0.5 rounded-md bg-white text-[#2563EB] font-medium border border-[#DBEAFE]">
                {user.role}
              </span>
            </button>
            <button
              onClick={onLogout}
              title="Sign Out"
              className="p-1.5 rounded-xl bg-[#F5F7FA] border border-[#E5EAF0] hover:border-[#EF4444]/50 text-[#64748B] hover:text-[#EF4444] cursor-pointer transition shrink-0"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        ) : (
          <button
            onClick={onOpenAuth}
            data-testid="open-login-btn"
            className="flex items-center gap-1 px-2.5 sm:px-3 py-1.5 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-semibold transition cursor-pointer whitespace-nowrap shadow-xs shrink-0"
          >
            <LogIn className="w-3.5 h-3.5" />
            <span>Sign In</span>
          </button>
        )}

        {/* Settings */}
        <button
          onClick={() => onNavigate('settings')}
          className={`p-1.5 rounded-xl border transition cursor-pointer shrink-0 ${
            activePage === 'settings'
              ? 'bg-[#EFF6FF] border-[#2563EB] text-[#2563EB]'
              : 'bg-[#F5F7FA] border-[#E5EAF0] text-[#64748B] hover:text-[#172033]'
          }`}
          title="System Settings"
        >
          <Settings className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
}
