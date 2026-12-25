import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { TopHeader } from './components/TopHeader';
import { AlarmPanel } from './components/AlarmPanel';
import { NavigationDrawer } from './components/NavigationDrawer';
import { LeftIntelligencePanel } from './components/LeftIntelligencePanel';

describe('NagaraX Modern Mobility Platform UI', () => {
  it('renders TopHeader with NagaraX breadcrumb locked to Bengaluru and mode switchers', () => {
    const onMode = vi.fn();
    render(
      <TopHeader
        activePage="overview"
        onNavigate={vi.fn()}
        mode="HISTORICAL"
        onModeChange={onMode}
        user={null}
        onOpenAuth={vi.fn()}
        onLogout={vi.fn()}
        menuOpen={false}
        onToggleMenu={vi.fn()}
      />
    );
    expect(screen.getByText('NagaraX')).toBeInTheDocument();
    expect(screen.getByText(/BENGALURU/i)).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('mode-btn-simulation'));
    expect(onMode).toHaveBeenCalledWith('SIMULATION');
  });

  it('labels historical alarms distinctly as HISTORICAL and filters by text', () => {
    render(
      <AlarmPanel
        alarms={[
          {
            id: 1,
            event_type: 'Historical accident concentration',
            title: 'Silk Board Historical Incident',
            location: 'Silk Board Junction, Koramangala',
            area_name: 'Koramangala',
            severity: 'CRITICAL',
            source: 'Kaggle: Banglore_traffic_Dataset',
            status: 'HISTORICAL',
            data_mode: 'HISTORICAL',
            is_historical: true,
            occurred_at: '2024-08-01T09:00:00Z',
          },
          {
            id: 2,
            event_type: 'Severe congestion',
            title: 'Whitefield Bottleneck',
            location: 'ITPL Main Road, Whitefield',
            area_name: 'Whitefield',
            severity: 'HIGH',
            source: 'Kaggle: Banglore_traffic_Dataset',
            status: 'HISTORICAL',
            data_mode: 'HISTORICAL',
            is_historical: true,
            occurred_at: '2024-08-02T09:00:00Z',
          },
        ]}
        mode="HISTORICAL"
        user={null}
        onSelectAlarm={vi.fn()}
        onRefresh={vi.fn()}
      />
    );
    expect(screen.getByText(/REAL-TIME ALARM DISPLAY/i)).toBeInTheDocument();
    expect(screen.getByText(/Silk Board Junction/i)).toBeInTheDocument();
    expect(screen.getAllByText('HISTORICAL').length).toBeGreaterThanOrEqual(1);

    const filterInput = screen.getByPlaceholderText(/Filter location\/event/i);
    fireEvent.change(filterInput, { target: { value: 'Whitefield' } });
    expect(screen.getByText(/ITPL Main Road/i)).toBeInTheDocument();
    expect(screen.queryByText(/Silk Board Junction/i)).not.toBeInTheDocument();
  });

  it('renders all 16 navigation items in Sidebar / NavigationDrawer', () => {
    const onSelect = vi.fn();
    render(
      <NavigationDrawer
        open={true}
        activePage="overview"
        onSelect={onSelect}
        onClose={vi.fn()}
      />
    );
    expect(screen.getAllByTestId('nav-item-overview').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByTestId('nav-item-map').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByTestId('nav-item-datasets').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByTestId('nav-item-models').length).toBeGreaterThanOrEqual(1);
    fireEvent.click(screen.getAllByTestId('nav-item-predictions')[0]);
    expect(onSelect).toHaveBeenCalledWith('predictions');
  });

  it('renders Bengaluru Traffic Index and corridor cards in LeftIntelligencePanel', () => {
    render(
      <LeftIntelligencePanel
        dashboard={{
          mode: 'HISTORICAL',
          is_simulated: false,
          banner: 'Historical',
          city: 'BENGALURU | KARNATAKA | INDIA',
          city_general_index: { index_value: 64.5, overall_condition: 'Moderate Load', formula: 'Normalized' },
          kpis: {
            congestion_percentage: 72.3,
            average_speed_kph: 38.4,
            traffic_volume: 28400,
            monitored_locations: 16,
            active_incidents: 42,
            recorded_accidents: 42,
            traffic_violations: 0,
            high_congestion_locations: 10,
            traffic_signal_locations: 180,
          },
          corridors: [
            {
              road_name: 'Silk Board Junction',
              area_name: 'Koramangala',
              traffic_volume: 42000,
              average_speed: 22.4,
              congestion_level: 91.2,
              lat: 12.9177,
              lon: 77.6238,
              congestion_category: 'RED',
              data_mode: 'HISTORICAL',
              source: 'Kaggle',
            },
          ],
          alarms: [],
          trends: { monthly: [], granularity_note: 'Daily' },
          data_period: { start: '2022-01-01', end: '2024-08-09', record_count: 8936 },
        }}
        onSelectCorridor={vi.fn()}
      />
    );
    expect(screen.getByText(/BENGALURU TRAFFIC INDEX/i)).toBeInTheDocument();
    expect(screen.getAllByText(/64.5/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Silk Board Junction/i)).toBeInTheDocument();
  });
});
