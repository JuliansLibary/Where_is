import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Settings as SettingsIcon, Camera, Mic, Shield, Info, CheckCircle, XCircle, Sliders } from 'lucide-react'
import { getCameras, getSystemStatus, getSettings, saveSettings, getCalibration, updateCalibration } from '../api/client'
import type { Camera as CameraType, AppSettings } from '../types'

export default function Settings() {
  const qc = useQueryClient()
  const [s, setS] = useState<AppSettings>({
    no_snapshots: false,
    delete_after_days: '30',
    voice_language: 'de',
    voice_sensitivity: 'medium',
  })
  const [settingsLoaded, setSettingsLoaded] = useState(false)
  const [calibrationCameraId, setCalibrationCameraId] = useState<string | null>(null)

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

  const { data: settingsData } = useQuery({
    queryKey: ['settings'],
    queryFn: getSettings,
  })

  useEffect(() => {
    if (settingsData && !settingsLoaded) {
      setS(settingsData)
      setSettingsLoaded(true)
    }
  }, [settingsData, settingsLoaded])

  const saveMutation = useMutation({
    mutationFn: saveSettings,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['settings'] }),
  })

  function toggle(key: keyof AppSettings) {
    setS((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  function handleSave() {
    saveMutation.mutate(s)
  }

  return (
    <div className="page">
      <div className="page-header">
        <div className="page-title">
          <SettingsIcon size={20} color="var(--accent)" />
          <h2>Einstellungen</h2>
        </div>
        <button className="btn btn--primary" onClick={handleSave} disabled={saveMutation.isPending}>
          {saveMutation.isSuccess ? <><CheckCircle size={14} /> Gespeichert</> : saveMutation.isPending ? 'Speichert…' : 'Speichern'}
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
                checked={s.no_snapshots}
                onChange={() => toggle('no_snapshots')}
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
              value={s.delete_after_days}
              onChange={(e) => setS((prev) => ({ ...prev, delete_after_days: e.target.value }))}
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
              value={s.voice_language}
              onChange={(e) => setS((prev) => ({ ...prev, voice_language: e.target.value }))}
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
              value={s.voice_sensitivity}
              onChange={(e) => setS((prev) => ({ ...prev, voice_sensitivity: e.target.value }))}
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
                      {cam.room_name && (
                        <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                          {cam.room_name}
                        </div>
                      )}
                    </div>
                  </div>
                  <button
                    className="btn btn--ghost"
                    style={{ fontSize: '0.72rem', padding: '0.25rem 0.5rem' }}
                    onClick={() => setCalibrationCameraId(cam.id)}
                  >
                    <Sliders size={12} />
                    Kalibrieren
                  </button>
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
            <InfoRow label="Status" value={status?.status ?? '—'} />
            <InfoRow label="Objekte (aktiv)" value={status ? `${status.database.active_objects}` : '—'} />
            <InfoRow label="Kameras (aktiv)" value={status ? `${status.cameras.filter(c => c.is_active).length} / ${status.cameras.length}` : '—'} />
            <InfoRow
              label="Aktivität (5 min)"
              value={status ? (status.recent_activity.has_activity_last_5min ? 'Ja' : 'Nein') : '—'}
            />
            {status?.timestamp && (
              <InfoRow
                label="Zuletzt geprüft"
                value={new Date(status.timestamp).toLocaleTimeString('de-DE')}
              />
            )}
          </div>
        </section>
      </div>

      {calibrationCameraId && (
        <CalibrationModal
          cameraId={calibrationCameraId}
          cameraName={cameras.find(c => c.id === calibrationCameraId)?.name ?? calibrationCameraId}
          onClose={() => setCalibrationCameraId(null)}
        />
      )}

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

function CalibrationModal({
  cameraId,
  cameraName,
  onClose,
}: {
  cameraId: string
  cameraName: string
  onClose: () => void
}) {
  const [roomWidth, setRoomWidth] = useState('8')
  const [roomHeight, setRoomHeight] = useState('6')
  const [saved, setSaved] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const { data: existing } = useQuery({
    queryKey: ['calibration', cameraId],
    queryFn: () => getCalibration(cameraId),
  }) as { data: Record<string, unknown> | undefined }

  async function handleSave() {
    setLoading(true)
    setError(null)
    try {
      await updateCalibration(cameraId, {
        room_width_m: parseFloat(roomWidth),
        room_height_m: parseFloat(roomHeight),
      })
      setSaved(true)
      setTimeout(onClose, 1200)
    } catch {
      setError('Fehler beim Speichern der Kalibrierung.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" style={{ maxWidth: 480 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Sliders size={18} color="var(--accent)" />
            <h3>Kalibrierung: {cameraName}</h3>
          </div>
          <button onClick={onClose} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-dim)' }}>
            ✕
          </button>
        </div>

        {!!(existing as Record<string, unknown>)?.is_calibrated && (
          <div className="badge badge--success" style={{ marginBottom: '1rem', display: 'inline-flex' }}>
            <CheckCircle size={12} />
            Bereits kalibriert
          </div>
        )}

        <p style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: '1.25rem', lineHeight: 1.5 }}>
          Gib die realen Raummaße (in Metern) ein. Diese werden für die Homographie-Berechnung benötigt,
          um Kamera-Pixelkoordinaten in Raumpositionen umzurechnen.
        </p>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '1.25rem' }}>
          <div>
            <label style={{ fontSize: '0.82rem', color: 'var(--text-dim)', display: 'block', marginBottom: 4 }}>
              Raumbreite (m)
            </label>
            <input
              className="input"
              type="number"
              min="1"
              max="50"
              step="0.5"
              value={roomWidth}
              onChange={(e) => setRoomWidth(e.target.value)}
            />
          </div>
          <div>
            <label style={{ fontSize: '0.82rem', color: 'var(--text-dim)', display: 'block', marginBottom: 4 }}>
              Raumtiefe (m)
            </label>
            <input
              className="input"
              type="number"
              min="1"
              max="50"
              step="0.5"
              value={roomHeight}
              onChange={(e) => setRoomHeight(e.target.value)}
            />
          </div>
        </div>

        {error && (
          <div style={{ color: 'var(--danger)', fontSize: '0.82rem', marginBottom: '0.75rem' }}>{error}</div>
        )}

        <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'flex-end' }}>
          <button className="btn btn--ghost" onClick={onClose}>Abbrechen</button>
          <button className="btn btn--primary" onClick={handleSave} disabled={loading}>
            {saved ? <><CheckCircle size={14} /> Gespeichert</> : loading ? 'Speichert…' : 'Kalibrierung speichern'}
          </button>
        </div>
      </div>
    </div>
  )
}
