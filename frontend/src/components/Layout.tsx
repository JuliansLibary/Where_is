import { NavLink } from 'react-router-dom'
import {
  Camera,
  Package,
  Search,
  Settings,
  Mic,
  Cpu,
  Wifi,
  WifiOff,
} from 'lucide-react'
import { useAppStore } from '../store'

interface Props {
  children: React.ReactNode
}

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', Icon: Cpu, end: true },
  { to: '/live', label: 'Live View', Icon: Camera },
  { to: '/inventory', label: 'Inventar', Icon: Package },
  { to: '/search', label: 'Suche', Icon: Search },
  { to: '/settings', label: 'Einstellungen', Icon: Settings },
]

export default function Layout({ children }: Props) {
  const wsConnected = useAppStore((s) => s.wsConnected)
  const voiceActive = useAppStore((s) => s.voiceActive)
  const setVoiceActive = useAppStore((s) => s.setVoiceActive)

  return (
    <div style={{ display: 'flex', height: '100%', width: '100%', overflow: 'hidden' }}>
      {/* ---- Sidebar ---- */}
      <aside className="sidebar">
        {/* Logo / brand */}
        <div className="sidebar__brand">
          <div className="sidebar__logo">
            <Cpu size={20} color="var(--accent)" />
          </div>
          <div>
            <div className="sidebar__name">JARVIS</div>
            <div className="sidebar__sub">Where_is v1.0</div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="sidebar__nav">
          {NAV_ITEMS.map(({ to, label, Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `sidebar__item${isActive ? ' sidebar__item--active' : ''}`
              }
            >
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        {/* Bottom: voice + status */}
        <div className="sidebar__footer">
          <button
            className={`sidebar__voice-btn${voiceActive ? ' sidebar__voice-btn--active' : ''}`}
            onClick={() => setVoiceActive(!voiceActive)}
            title="Spracheingabe"
          >
            <Mic size={17} />
            <span>Sprache</span>
            {voiceActive && <span className="voice-dot" />}
          </button>

          <div className="sidebar__connection">
            {wsConnected ? (
              <>
                <Wifi size={13} color="var(--success)" />
                <span style={{ color: 'var(--success)' }}>Verbunden</span>
              </>
            ) : (
              <>
                <WifiOff size={13} color="var(--text-muted)" />
                <span style={{ color: 'var(--text-muted)' }}>Offline</span>
              </>
            )}
          </div>
        </div>
      </aside>

      {/* ---- Main content ---- */}
      <main style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
        {children}
      </main>

      <style>{`
        .sidebar {
          width: var(--sidebar-width);
          min-width: var(--sidebar-width);
          background: var(--surface);
          border-right: 1px solid var(--border);
          display: flex;
          flex-direction: column;
          padding: 1rem 0;
          overflow: hidden;
        }

        .sidebar__brand {
          display: flex;
          align-items: center;
          gap: 0.6rem;
          padding: 0.25rem 1rem 1.25rem;
          border-bottom: 1px solid var(--border);
          margin-bottom: 0.75rem;
        }

        .sidebar__logo {
          width: 34px;
          height: 34px;
          background: var(--accent-dim);
          border: 1px solid var(--border-hover);
          border-radius: var(--radius-sm);
          display: flex;
          align-items: center;
          justify-content: center;
          flex-shrink: 0;
        }

        .sidebar__name {
          font-weight: 700;
          font-size: 0.95rem;
          letter-spacing: 0.12em;
          color: var(--accent);
        }

        .sidebar__sub {
          font-size: 0.68rem;
          color: var(--text-muted);
          letter-spacing: 0.04em;
        }

        .sidebar__nav {
          flex: 1;
          display: flex;
          flex-direction: column;
          gap: 2px;
          padding: 0 0.5rem;
        }

        .sidebar__item {
          display: flex;
          align-items: center;
          gap: 0.6rem;
          padding: 0.55rem 0.75rem;
          border-radius: var(--radius-sm);
          color: var(--text-dim);
          font-size: 0.85rem;
          font-weight: 500;
          text-decoration: none;
          transition: all var(--transition);
          border: 1px solid transparent;
        }

        .sidebar__item:hover {
          color: var(--text);
          background: rgba(255,255,255,0.04);
          border-color: var(--border);
          text-decoration: none;
        }

        .sidebar__item--active {
          color: var(--accent) !important;
          background: var(--accent-dim) !important;
          border-color: var(--border-hover) !important;
        }

        .sidebar__footer {
          padding: 0.75rem 0.5rem 0;
          border-top: 1px solid var(--border);
          margin-top: auto;
          display: flex;
          flex-direction: column;
          gap: 0.4rem;
        }

        .sidebar__voice-btn {
          display: flex;
          align-items: center;
          gap: 0.6rem;
          padding: 0.55rem 0.75rem;
          border-radius: var(--radius-sm);
          color: var(--text-dim);
          font-size: 0.85rem;
          font-weight: 500;
          background: none;
          border: 1px solid transparent;
          cursor: pointer;
          width: 100%;
          transition: all var(--transition);
          position: relative;
        }

        .sidebar__voice-btn:hover {
          color: var(--text);
          background: rgba(255,255,255,0.04);
          border-color: var(--border);
        }

        .sidebar__voice-btn--active {
          color: var(--accent) !important;
          background: var(--accent-dim) !important;
          border-color: var(--border-hover) !important;
        }

        .voice-dot {
          width: 7px;
          height: 7px;
          background: var(--accent);
          border-radius: 50%;
          margin-left: auto;
          animation: glow-pulse 1.4s ease-in-out infinite;
        }

        .sidebar__connection {
          display: flex;
          align-items: center;
          gap: 5px;
          padding: 0.3rem 0.75rem;
          font-size: 0.72rem;
        }
      `}</style>
    </div>
  )
}
