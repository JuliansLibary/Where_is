import { useQuery } from '@tanstack/react-query'
import { formatDistanceToNow, format } from 'date-fns'
import { de } from 'date-fns/locale'
import { Package, Eye, Activity, Cpu, Clock, Mic } from 'lucide-react'
import { useAppStore } from '../store'
import { getObjects, getRecentObservations, getSystemStatus } from '../api/client'
import type { WhereisObject } from '../types'

export default function Dashboard() {
  const setVoiceActive = useAppStore((s) => s.setVoiceActive)

  const { data: objects = [] } = useQuery({
    queryKey: ['objects'],
    queryFn: () => getObjects(),
    refetchInterval: 10_000,
  })

  const { data: observations = [] } = useQuery({
    queryKey: ['observations', 'recent'],
    queryFn: () => getRecentObservations(3600, 10),
    refetchInterval: 8_000,
  })

  const { data: status } = useQuery({
    queryKey: ['status'],
    queryFn: getSystemStatus,
    refetchInterval: 15_000,
  })

  const visibleCount = objects.filter((o: WhereisObject) => o.is_currently_visible).length
  const lastActivity = observations[0]?.timestamp

  return (
    <div className="page">
      <div className="page-header">
        <div className="page-title">
          <Cpu size={20} color="var(--accent)" />
          <h2>Dashboard</h2>
        </div>
        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
          {format(new Date(), 'EEEE, dd. MMMM yyyy', { locale: de })}
        </div>
      </div>

      {/* Stats row */}
      <div className="grid-4" style={{ marginBottom: '1.5rem' }}>
        <div className="stat-card">
          <div className="stat-card__label">Objekte gesamt</div>
          <div className="stat-card__value" style={{ color: 'var(--accent)' }}>
            {status?.database?.active_objects ?? objects.length}
          </div>
          <div className="stat-card__sub">in der Datenbank</div>
        </div>

        <div className="stat-card">
          <div className="stat-card__label">Aktuell sichtbar</div>
          <div className="stat-card__value" style={{ color: 'var(--success)' }}>
            {visibleCount}
          </div>
          <div className="stat-card__sub">im Kamerabild</div>
        </div>

        <div className="stat-card">
          <div className="stat-card__label">Erkennungen heute</div>
          <div className="stat-card__value" style={{ color: 'var(--warning)' }}>
            {status?.recent_activity?.has_activity_last_5min ? '✓' : '—'}
          </div>
          <div className="stat-card__sub">Detektionen</div>
        </div>

        <div className="stat-card">
          <div className="stat-card__label">Letzte Aktivität</div>
          <div className="stat-card__value" style={{ fontSize: '1.1rem', paddingTop: '0.4rem' }}>
            {lastActivity
              ? formatDistanceToNow(new Date(lastActivity), { addSuffix: true, locale: de })
              : '—'}
          </div>
          <div className="stat-card__sub">Observation</div>
        </div>
      </div>

      {/* Two-column layout */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.25rem' }}>
        {/* Recent observations */}
        <div className="card" style={{ gridColumn: '1' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
            <Activity size={16} color="var(--accent)" />
            <h3>Letzte Erkennungen</h3>
          </div>

          {observations.length === 0 ? (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', textAlign: 'center', padding: '2rem 0' }}>
              Noch keine Erkennungen
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {observations.slice(0, 10).map((obs) => (
                <div key={obs.id} className="obs-row">
                  <div className="obs-row__dot" />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text)', fontWeight: 500 }}>
                      {obs.object_user_name || obs.object_auto_label || (obs.object_id ? `Objekt ${obs.object_id.slice(0, 8)}…` : 'Unbekannt')}
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      {obs.camera_id ? `Kamera ${obs.camera_id.slice(0, 8)}…` : 'Unbekannte Kamera'}
                    </div>
                  </div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
                    {formatDistanceToNow(new Date(obs.timestamp), { addSuffix: true, locale: de })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Currently visible + quick voice */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div className="card">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
              <Eye size={16} color="var(--success)" />
              <h3>Aktuell sichtbar</h3>
            </div>

            {visibleCount === 0 ? (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                Keine Objekte gerade im Bild
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {objects
                  .filter((o: WhereisObject) => o.is_currently_visible)
                  .map((o: WhereisObject) => (
                    <div key={o.id} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <Package size={13} color="var(--success)" />
                      <span style={{ fontSize: '0.85rem', color: 'var(--text)' }}>
                        {o.user_name || o.auto_label}
                      </span>
                      <span className="badge badge--success" style={{ marginLeft: 'auto' }}>Live</span>
                    </div>
                  ))}
              </div>
            )}
          </div>

          {/* Quick voice */}
          <div className="card" style={{ textAlign: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem', justifyContent: 'center' }}>
              <Mic size={16} color="var(--accent)" />
              <h3>Schnellzugriff Sprache</h3>
            </div>
            <p style={{ fontSize: '0.82rem', marginBottom: '1rem' }}>
              "Wo ist mein Schlüssel?" — einfach fragen
            </p>
            <button className="btn btn--primary" style={{ width: '100%', justifyContent: 'center' }} onClick={() => setVoiceActive(true)}>
              <Mic size={15} />
              Spracheingabe starten
            </button>

            <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
              {[
                'Wo ist mein Schlüssel?',
                'Siehst du gerade meinen Teller?',
                'Wie spät ist es?',
              ].map((example) => (
                <div key={example} style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                  <Clock size={10} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                  {example}
                </div>
              ))}
            </div>
          </div>

          {/* System status mini */}
          {status && (
            <div className="card">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <Cpu size={14} color="var(--accent)" />
                <h4>System</h4>
                <span className="badge badge--success" style={{ marginLeft: 'auto' }}>Online</span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem 1rem', fontSize: '0.78rem' }}>
                <div style={{ color: 'var(--text-dim)' }}>Version</div>
                <div style={{ color: 'var(--text)' }}>{status.version}</div>
                <div style={{ color: 'var(--text-dim)' }}>Objekte</div>
                <div style={{ color: 'var(--text)' }}>{status.database?.active_objects ?? '—'}</div>
                <div style={{ color: 'var(--text-dim)' }}>Kameras</div>
                <div style={{ color: 'var(--text)' }}>{status.cameras?.filter(c => c.is_active).length ?? 0}/{status.cameras?.length ?? 0} aktiv</div>
              </div>
            </div>
          )}
        </div>
      </div>

      <style>{`
        .obs-row {
          display: flex;
          align-items: center;
          gap: 0.75rem;
          padding: 0.5rem 0;
          border-bottom: 1px solid var(--border);
        }
        .obs-row:last-child { border-bottom: none; }
        .obs-row__dot {
          width: 7px;
          height: 7px;
          border-radius: 50%;
          background: var(--accent);
          flex-shrink: 0;
        }
      `}</style>
    </div>
  )
}
