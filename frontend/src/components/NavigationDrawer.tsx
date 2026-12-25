import {
  AlertTriangle,
  BarChart3,
  Brain,
  Clock,
  Cpu,
  Database,
  FileSpreadsheet,
  Flame,
  Gauge,
  LayoutDashboard,
  Map as MapIcon,
  MapPin,
  Navigation,
  Network,
  Plug,
  Settings,
  ShieldAlert,
  Users,
  X,
} from 'lucide-react';
import type { PageId } from '../types/api';

interface NavigationDrawerProps {
  open: boolean;
  activePage: PageId;
  onSelect: (page: PageId) => void;
  onClose: () => void;
}

export const NAV_ITEMS: Array<{ id: PageId; label: string; group: string; icon: any }> = [
  { id: 'overview', label: 'Command Centre Overview', group: 'Operations', icon: LayoutDashboard },
  { id: 'map', label: 'Bengaluru Traffic Map', group: 'Operations', icon: MapIcon },
  { id: 'incidents', label: 'Incident Management', group: 'Operations', icon: AlertTriangle },
  { id: 'density', label: 'Traffic Density Analytics', group: 'Traffic Analytics', icon: BarChart3 },
  { id: 'congestion', label: 'Congestion Intelligence', group: 'Traffic Analytics', icon: Gauge },
  { id: 'peak-hours', label: 'Peak-Hour Analytics', group: 'Traffic Analytics', icon: Clock },
  { id: 'hotspots', label: 'Accident Hotspot Analysis', group: 'Safety & GIS', icon: Flame },
  { id: 'violations', label: 'Traffic Violation Analytics', group: 'Safety & GIS', icon: ShieldAlert },
  { id: 'road-network', label: 'Road Network Intelligence', group: 'Safety & GIS', icon: Network },
  { id: 'predictions', label: 'Traffic Prediction', group: 'ML & Reporting', icon: Brain },
  { id: 'models', label: 'Model Performance', group: 'ML & Reporting', icon: Cpu },
  { id: 'reports', label: 'Reports & Insights', group: 'ML & Reporting', icon: FileSpreadsheet },
  { id: 'datasets', label: 'Dataset Management', group: 'Platform & Data', icon: Database },
  { id: 'data-sources', label: 'Data Source Management', group: 'Platform & Data', icon: Plug },
  { id: 'settings', label: 'System Settings', group: 'Administration', icon: Settings },
  { id: 'users', label: 'User Management', group: 'Administration', icon: Users },
];

function SidebarContent({
  activePage,
  onSelect,
  onClose,
  showCloseButton,
}: {
  activePage: PageId;
  onSelect: (page: PageId) => void;
  onClose: () => void;
  showCloseButton?: boolean;
}) {
  const groups = Array.from(new Set(NAV_ITEMS.map((i) => i.group)));

  return (
    <div className="flex flex-col h-full bg-[#FFFFFF] border-r border-[#E5EAF0] select-none">
      {/* Brand Header */}
      <div className="flex items-center justify-between px-4 h-16 border-b border-[#E5EAF0] shrink-0">
        <button
          onClick={() => {
            onSelect('overview');
            onClose();
          }}
          className="flex items-center gap-2.5 text-left cursor-pointer"
        >
          <div className="w-9 h-9 rounded-xl bg-[#2563EB] flex items-center justify-center shadow-xs">
            <Navigation className="w-4 h-4 text-white" />
          </div>
          <div>
            <div className="text-[15px] font-bold tracking-tight text-[#172033] leading-none">
              Nagara<span className="text-[#2563EB]">X</span>
            </div>
            <div className="text-[11px] font-medium text-[#64748B] mt-0.5">
              Smart Mobility Suite
            </div>
          </div>
        </button>

        {showCloseButton && (
          <button
            onClick={onClose}
            aria-label="Close navigation"
            className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F0F4F8] hover:text-[#172033] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Menu Groups */}
      <div className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {groups.map((grp) => (
          <div key={grp}>
            <div className="px-2.5 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              {grp}
            </div>
            <div className="space-y-0.5">
              {NAV_ITEMS.filter((i) => i.group === grp).map((item) => {
                const Icon = item.icon;
                const active = activePage === item.id;
                return (
                  <button
                    key={item.id}
                    data-testid={`nav-item-${item.id}`}
                    onClick={() => {
                      onSelect(item.id);
                      onClose();
                    }}
                    className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-xl text-[13px] transition cursor-pointer ${
                      active
                        ? 'bg-[#EFF6FF] text-[#2563EB] font-semibold border border-[#BFDBFE]'
                        : 'text-[#64748B] hover:text-[#172033] hover:bg-[#F0F4F8] font-medium border border-transparent'
                    }`}
                  >
                    <Icon
                      className={`w-4 h-4 shrink-0 ${
                        active ? 'text-[#2563EB]' : 'text-[#64748B]'
                      }`}
                    />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Footer City Lock Indicator */}
      <div className="p-3 border-t border-[#E5EAF0] bg-[#F5F7FA]/60 shrink-0">
        <div className="flex items-center gap-2 px-2.5 py-2 rounded-xl bg-white border border-[#E5EAF0]">
          <span className="w-2 h-2 rounded-full bg-[#10B981] shrink-0" />
          <div className="min-w-0">
            <div className="text-[11px] font-semibold text-[#172033] flex items-center gap-1 truncate">
              <MapPin className="w-3 h-3 text-[#2563EB] shrink-0" />
              <span>Bengaluru, KA</span>
            </div>
            <div className="font-mono-num text-[10px] text-[#64748B]">12.9716, 77.5946</div>
          </div>
        </div>
      </div>
    </div>
  );
}

/**
 * Responsive Navigation:
 * - Persistent fixed-width (w-64) left sidebar on desktop (lg+)
 * - Collapsible slide-over drawer when `open` is true on mobile/tablet (and in standalone unit tests)
 */
export function NavigationDrawer({
  open,
  activePage,
  onSelect,
  onClose,
}: NavigationDrawerProps) {
  return (
    <>
      {/* Persistent Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:shrink-0 lg:flex-col h-full">
        <SidebarContent activePage={activePage} onSelect={onSelect} onClose={onClose} />
      </aside>

      {/* Mobile / Drawer Overlay */}
      {open && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#172033]/35 backdrop-blur-xs"
            onClick={onClose}
          />
          <nav className="relative z-10 w-72 max-w-[85vw] h-full shadow-2xl">
            <SidebarContent
              activePage={activePage}
              onSelect={onSelect}
              onClose={onClose}
              showCloseButton
            />
          </nav>
        </div>
      )}
    </>
  );
}
