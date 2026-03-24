import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Settings as SettingsIcon, Camera, Mic, Shield, Info, CheckCircle, XCircle } from 'lucide-react'
import { getCameras, getSystemStatus } from '../api/client'
import type { Camera as CameraType } from '../types'

interface SettingsState {
  noSnapshots: boolean
  deleteAfterDays: string
  voiceLanguage: string
  voiceSensitivity: string
}

export default function Settings() {
  const [s, setS] = useState<SettingsState>({
    noSnapshots: false,
    deleteAfterDays: '30',
    voiceLanguage: 'de',
    voiceSensitivity: 'medium',
  })
  const [saved, setSaved] = useState(false)

  const { data: cameras = [] } = useQuery({
    queryKey: ['cameras'],
    queryFn: getCameras,
    refetchInterval: 30_000,
  })

  const { data: status } = useQuery({
    queryKey: ['status'],
    queryFn: getSystemStatus,
    refetchInterval: 30_000,
  })

  function toggle(key: keyof SettingsState) {
    setS((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  function handleSave() {
    setSaved(true)
    setTimeout(() => setSaved(false), 2500)
  }

  return (
    <div className="page">
      <div className="page-header">
        <div className="page-title">
          <SettingsIcon size={20} color="var(--accent)" />
          <h2>Einstellungen</h2>
        </div>
        <button className="btn btn--primary" onClick={handleSave}>
          {saved ? <><CheckCircle size={14} /> Gespeichert</> : 'Speichern'}
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem', alignItems: 'start' }}>
        {/* Privacy */}
        <section className="settings-section">
          <div className="settings-section__header">
            <Shield size={16} color="var(--accent)" />
            <h3>Datenschutz</h3>
          </div>

          <div className="settings-row">
            <div>
              <div className="settings-row__label">Keine Snapshots speichern</div>
              <div className="settings-row__desc">
                Kamerabilder werden nur im Arbeitsspeicher verarbeitet und nicht auf dem Datenträger gespeichert.
              </div>
            </div>
            <label className="toggle">
              <input
                type="checkbox"
                checked={s.noSnapshots}
                onChange={() => toggle('noSnapshots')}
              />
              <span className="toggle-slider" />
            </label>
          </div>

          <div className="settings-row">
            <div>
              <div className="settings-row__label">Metadaten löschen nach</div>
              <div className="settings-row__desc">
                Erkennungsmetadaten werden automatisch nach dem gewählten Zeitraum entfernt.
              </div>
            </div>
            <select
              className="input select"
              style={{ width: '120px', flexShrink: 0 }}
              value={s.deleteAfterDays}
              onChange={(e) => setS((prev) => ({ ...prev, deleteAfterDays: e.target.value }))}
            >
              <option value="7">7 Tagen</option>
              <option value="14">14 Tagen</option>
              <option value="30">30 Tagen</option>
              <option value="90">90 Tagen</option>
              <option value="never">Nie</option>
            </select>
          </div>
        </section>

        {/* Voice */}
        <section className="settings-section">
          <div className="settings-section__header">
            <Mic size={16} color="var(--accent)" />
            <h3>Spracheingabe</h3>
          </div>

          <div className="settings-row">
            <div>
              <div className="settings-row__label">Sprache</div>
              <div className="settings-row__desc">Sprache für Erkennung und Ausgabe</div>
            </div>
            <select
              className="input select"
              style={{ width: '130px', flexShrink: 0 }}
              value={s.voiceLanguage}
              onChange={(e) => setS((prev) => ({ ...prev, voiceLanguage: e.target.value }))}
            >
              <option value="de">Deutsch</option>
              <option value="en">English</option>
              <option value="fr">Français</option>
              <option value="es">Español</option>
            </select>
          </div>

          <div className="settings-row">
            <div>
              <div className="settings-row__label">Empfindlichkeit</div>
              <div className="settings-row__desc">Mikrofon-Erkennungsschwelle</div>
            </div>
            <select
              className="input select"
              style={{ width: '130px', flexShrink: 0 }}
              value={s.voiceSensitivity}
              onChange={(e) => setS((prev) => ({ ...prev, voiceSensitivity: e.target.value }))}
            >
              <option value="low">Niedrig</option>
              <option value="medium">Mittel</option>
              <option value="high">Hoch</option>
            </select>
          </div>
        </section>

        {/* Camera list */}
        <section className="settings-section">
          <div className="settings-section__header">
            <Camera size={16} color="var(--accent)" />
            <h3>Kameras</h3>
            <span className="badge badge--accent" style={{ marginLeft: 'auto' }}>{cameras.length}</span>
          </div>

          {cameras.length === 0 ? (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', padding: '1rem 0' }}>
              Keine Kameras konfiguriert
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {cameras.map((cam: CameraType) => (
                <div key={cam.id} className="camera-row">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    {cam.is_active ? (
                      <CheckCircle size={14} color="var(--success)" />
                    ) : (
                      <XCircle size={14} color="var(--danger)" />
                    )}
                    <div>
                      <div style={{ fontSize: '0.85rem', fontWeight: 500, color: 'var(--text)' }}>
                        {cam.name}
                      </div>
                      {cam.location_description && (
                        <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                          {cam.location_description}
                        </div>
                      )}
                    </div>
                  </div>
                  <div style={{ textAlign: 'right', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                    {cam.resolution_w && cam.resolution_h && (
                      <div>{cam.resolution_w}×{cam.resolution_h}</div>
                    )}
                    {cam.fps && <div>{cam.fps} fps</div>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* System info */}
        <section className="settings-section">
          <div className="settings-section__header">
            <Info size={16} color="var(--accent)" />
            <h3>Systeminformationen</h3>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', fontSize: '0.82rem' }}>
            <InfoRow label="Version" value={status?.version ?? '—'} />
            <InfoRow label="Datenbank" value={status ? `${status.db_size_mb.toFixed(2)} MB` : '—'} />
            <InfoRow label="Objekte" value={status ? `${status.object_count}` : '—'} />
            <InfoRow label="Erkennungen gesamt" value={status ? `${status.observation_count}` : '—'} />
            <InfoRow label="Kameras (aktiv)" value={status ? `${status.active_cameras} / ${status.camera_count}` : '—'} />
            <InfoRow
              label="Laufzeit"
              value={status ? formatUptime(status.uptime_seconds) : '—'}
            />
            {status?.last_detection_at && (
              <InfoRow
                label="Letzte Erkennung"
                value={new Date(status.last_detection_at).toLocaleString('de-DE')}
              />
            )}
          </div>
        </section>
      </div>

      <style>{`
        .settings-section {
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: var(--radius);
          padding: 1.25rem;
          display: flex;
          flex-direction: column;
          gap: 1rem;
        }

        .settings-section__header {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          padding-bottom: 0.75rem;
          border-bottom: 1px solid var(--border);
        }

        .settings-row {
          display: flex;
          align-items: flex-start;
          justify-content: space-between;
          gap: 1rem;
        }

        .settings-row__label {
          font-size: 0.88rem;
          font-weight: 500;
          color: var(--text);
          margin-bottom: 3px;
        }

        .settings-row__desc {
          font-size: 0.75rem;
          color: var(--text-muted);
          line-height: 1.4;
        }

        .camera-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          padding: 0.6rem 0.75rem;
          background: var(--surface-3);
          border: 1px solid var(--border);
          border-radius: var(--radius-sm);
        }
      `}</style>
    </div>
  )
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
      <span style={{ color: 'var(--text-muted)' }}>{label}</span>
      <span style={{ color: 'var(--text)', fontWeight: 500 }}>{value}</span>
    </div>
  )
}

function formatUptime(seconds: number): string {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = seconds % 60
  if (h > 0) return `${h}h ${m}m`
  if (m > 0) return `${m}m ${s}s`
  return `${s}s`
}
