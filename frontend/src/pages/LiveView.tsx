import { useState, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { formatDistanceToNow } from 'date-fns'
import { de } from 'date-fns/locale'
import { Camera, Eye, EyeOff, RefreshCw, MapPin, X } from 'lucide-react'
import { getObjects } from '../api/client'
import { useAppStore } from '../store'
import RoomMap from '../components/RoomMap'
import type { WhereisObject } from '../types'

const THIRTY_SECONDS = 30_000

function isRecentlySeen(obj: WhereisObject): boolean {
  if (obj.is_currently_visible) return true
  const ts = obj.last_observation?.timestamp ?? obj.updated_at
  if (!ts) return false
  return Date.now() - new Date(ts).getTime() < THIRTY_SECONDS
}

export default function LiveView() {
  const selectedObject = useAppStore((s) => s.selectedObject)
  const setSelectedObject = useAppStore((s) => s.setSelectedObject)

  const { data: objects = [], refetch, isFetching } = useQuery({
    queryKey: ['objects', 'live'],
    queryFn: () => getObjects(),
    refetchInterval: 5_000,
  })

  // Auto-refresh timer display
  const [countdown, setCountdown] = useState(5)
  useEffect(() => {
    const id = setInterval(() => setCountdown((c) => (c <= 1 ? 5 : c - 1)), 1000)
    return () => clearInterval(id)
  }, [])

  const visibleNow = objects.filter((o: WhereisObject) => isRecentlySeen(o))
  const totalPositioned = objects.filter(
    (o: WhereisObject) => o.last_observation != null,
  ).length

  return (
    <div className="page">
      <div className="page-header">
        <div className="page-title">
          <Camera size={20} color="var(--accent)" />
          <h2>Live View</h2>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
            Aktualisiert in {countdown}s
          </span>
          <button
            className="btn btn--ghost"
            onClick={() => { refetch(); setCountdown(5) }}
            disabled={isFetching}
          >
            <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />
            Aktualisieren
          </button>
        </div>
      </div>

      {/* Stats row */}
      <div className="grid-3" style={{ marginBottom: '1.25rem' }}>
        <div className="stat-card">
          <div className="stat-card__label">Objekte mit Position</div>
          <div className="stat-card__value">{totalPositioned}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">Aktuell sichtbar (30s)</div>
          <div className="stat-card__value" style={{ color: 'var(--success)' }}>
            {visibleNow.length}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">Zuletzt aktualisiert</div>
          <div className="stat-card__value" style={{ fontSize: '1rem', paddingTop: '0.5rem' }}>
            {new Date().toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
          </div>
        </div>
      </div>

      {/* Main area: map + detail panel */}
      <div style={{ display: 'grid', gridTemplateColumns: selectedObject ? '1fr 300px' : '1fr', gap: '1.25rem', alignItems: 'start' }}>
        {/* Room map */}
        <div>
          <div style={{ marginBottom: '0.6rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <MapPin size={14} color="var(--accent)" />
            <span style={{ fontSize: '0.78rem', color: 'var(--text-dim)' }}>
              Klicke auf ein Objekt für Details
            </span>
          </div>
          <RoomMap
            objects={objects}
            onObjectClick={setSelectedObject}
            selectedObjectId={selectedObject?.id}
          />

          {/* Legend */}
          <div style={{ display: 'flex', gap: '1.25rem', marginTop: '0.75rem', fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
              <span style={{ width: 10, height: 10, borderRadius: '50%', background: 'var(--success)', display: 'inline-block' }} />
              Aktuell sichtbar
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
              <span style={{ width: 10, height: 10, borderRadius: '50%', background: 'var(--accent)', display: 'inline-block', opacity: 0.65 }} />
              Zuletzt gesehen
            </span>
          </div>
        </div>

        {/* Detail panel */}
        {selectedObject && (
          <ObjectDetailPanel
            object={selectedObject}
            onClose={() => setSelectedObject(null)}
          />
        )}
      </div>

      {/* Object list below map */}
      <div style={{ marginTop: '1.5rem' }}>
        <h3 style={{ marginBottom: '0.75rem', color: 'var(--text-dim)', fontSize: '0.85rem', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
          Alle Objekte
        </h3>
        <div className="grid-4">
          {objects.map((obj: WhereisObject) => (
            <button
              key={obj.id}
              className={`live-obj-btn${selectedObject?.id === obj.id ? ' live-obj-btn--selected' : ''}`}
              onClick={() => setSelectedObject(selectedObject?.id === obj.id ? null : obj)}
            >
              {isRecentlySeen(obj) ? (
                <Eye size={13} color="var(--success)" />
              ) : (
                <EyeOff size={13} color="var(--text-muted)" />
              )}
              <span>{obj.user_name || obj.auto_label}</span>
            </button>
          ))}
        </div>
      </div>

      <style>{`
        .live-obj-btn {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          padding: 0.5rem 0.75rem;
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: var(--radius-sm);
          color: var(--text-dim);
          font-size: 0.82rem;
          cursor: pointer;
          transition: all var(--transition);
          text-align: left;
          overflow: hidden;
          white-space: nowrap;
          text-overflow: ellipsis;
        }
        .live-obj-btn:hover {
          border-color: var(--border-hover);
          color: var(--text);
        }
        .live-obj-btn--selected {
          border-color: var(--accent) !important;
          color: var(--accent) !important;
          background: var(--accent-dim) !important;
        }
      `}</style>
    </div>
  )
}

function ObjectDetailPanel({
  object,
  onClose,
}: {
  object: WhereisObject
  onClose: () => void
}) {
  const obs = object.last_observation
  const lastSeenTs = obs?.timestamp ?? object.updated_at
  const lastSeen = lastSeenTs
    ? formatDistanceToNow(new Date(lastSeenTs), { addSuffix: true, locale: de })
    : 'unbekannt'

  return (
    <div className="card animate-scale-in" style={{ position: 'sticky', top: 0 }}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '1rem' }}>
        <div>
          <h3>{object.user_name || object.auto_label}</h3>
          {object.category?.name && (
            <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', marginTop: 2 }}>
              {object.category.name}
            </div>
          )}
        </div>
        <button
          onClick={onClose}
          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-dim)', padding: 4 }}
        >
          <X size={16} />
        </button>
      </div>

      <div style={{ marginBottom: '0.75rem' }}>
        {object.is_currently_visible ? (
          <span className="badge badge--success">
            <Eye size={10} />
            Aktuell sichtbar
          </span>
        ) : (
          <span className="badge badge--muted">
            <EyeOff size={10} />
            Nicht sichtbar
          </span>
        )}
      </div>

      <hr className="divider" />

      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: '0.82rem' }}>
        <DetailRow label="Zuletzt gesehen" value={lastSeen} />
        <DetailRow label="Kamera" value={obs?.camera_id ? `Kamera ${obs.camera_id.slice(0, 8)}…` : '—'} />
        {obs && (obs.position_x != null || obs.bbox_x != null) && (
          <DetailRow
            label="Position"
            value={`(${(obs.position_x ?? obs.bbox_x ?? 0).toFixed(2)}m, ${(obs.position_y ?? obs.bbox_y ?? 0).toFixed(2)}m)`}
          />
        )}
        {obs && obs.bbox_w != null && obs.bbox_h != null && (
          <DetailRow
            label="Größe"
            value={`${obs.bbox_w.toFixed(0)} × ${obs.bbox_h.toFixed(0)} px`}
          />
        )}
        {obs?.confidence != null && (
          <DetailRow label="Konfidenz" value={`${(obs.confidence * 100).toFixed(1)}%`} />
        )}
        <DetailRow label="Erkennungen" value={`${object.observation_count ?? 0}`} />
      </div>
    </div>
  )
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem' }}>
      <span style={{ color: 'var(--text-muted)' }}>{label}</span>
      <span style={{ color: 'var(--text)', fontWeight: 500, textAlign: 'right' }}>{value}</span>
    </div>
  )
}
