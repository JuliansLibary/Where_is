import { useState, useRef } from 'react'
import { useQuery } from '@tanstack/react-query'
import { formatDistanceToNow } from 'date-fns'
import { de } from 'date-fns/locale'
import { Search as SearchIcon, Mic, MapPin, Eye, EyeOff, Package, Clock } from 'lucide-react'
import { getObjects, sendVoiceCommand } from '../api/client'
import { useAppStore } from '../store'
import RoomMap from '../components/RoomMap'
import type { WhereisObject } from '../types'

export default function Search() {
  const [query, setQuery] = useState('')
  const [voiceResult, setVoiceResult] = useState<string | null>(null)
  const [isVoiceLoading, setIsVoiceLoading] = useState(false)
  const [selectedObject, setSelectedObject] = useState<WhereisObject | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const setVoiceActive = useAppStore((s) => s.setVoiceActive)

  const { data: objects = [] } = useQuery({
    queryKey: ['objects'],
    queryFn: () => getObjects(),
    refetchInterval: 10_000,
  })

  // Filter objects by search query
  const results: WhereisObject[] = query.trim()
    ? objects.filter((o: WhereisObject) =>
        (o.user_name || o.auto_label || '').toLowerCase().includes(query.toLowerCase()) ||
        o.category?.name?.toLowerCase().includes(query.toLowerCase()),
      )
    : []

  async function handleVoiceSearch() {
    if (!query.trim()) {
      setVoiceActive(true)
      return
    }
    setIsVoiceLoading(true)
    setVoiceResult(null)
    try {
      const resp = await sendVoiceCommand(`Wo ist ${query}?`)
      setVoiceResult(resp.response_text)
    } catch (err) {
      setVoiceResult('Fehler bei der Sprachverarbeitung.')
    } finally {
      setIsVoiceLoading(false)
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <div className="page-title">
          <SearchIcon size={20} color="var(--accent)" />
          <h2>Objekt suchen</h2>
        </div>
      </div>

      {/* Large search input */}
      <div className="search-hero">
        <div className="search-hero__bar">
          <SearchIcon size={20} color="var(--text-muted)" className="search-hero__icon" />
          <input
            ref={inputRef}
            className="search-hero__input"
            placeholder="z.B. Schlüssel, Brille, Geldbörse…"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setVoiceResult(null) }}
            onKeyDown={(e) => e.key === 'Enter' && query && handleVoiceSearch()}
            autoFocus
          />
          <button
            className={`search-hero__mic${isVoiceLoading ? ' search-hero__mic--loading' : ''}`}
            onClick={handleVoiceSearch}
            title="Mit Sprache fragen"
            disabled={isVoiceLoading}
          >
            {isVoiceLoading ? <div className="spinner" style={{ width: 18, height: 18 }} /> : <Mic size={18} />}
          </button>
        </div>

        <div className="search-hero__hints">
          {['Schlüssel', 'Brille', 'Handy', 'Geldbörse', 'Fernbedienung'].map((hint) => (
            <button
              key={hint}
              className="search-hint"
              onClick={() => { setQuery(hint); inputRef.current?.focus() }}
            >
              {hint}
            </button>
          ))}
        </div>
      </div>

      {/* Voice response */}
      {voiceResult && (
        <div className="search-voice-result animate-fade-in">
          <div className="search-voice-result__label">
            <Mic size={13} />
            JARVIS antwortet
          </div>
          <div className="search-voice-result__text">{voiceResult}</div>
        </div>
      )}

      {/* Results */}
      {query.trim() && (
        <>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-dim)', margin: '1.25rem 0 0.75rem' }}>
            {results.length === 0
              ? `Keine Ergebnisse für "${query}"`
              : `${results.length} Ergebnis${results.length !== 1 ? 'se' : ''} für "${query}"`}
          </div>

          {results.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: selectedObject ? '1fr 1fr' : '1fr', gap: '1.25rem', alignItems: 'start' }}>
              {/* Results list */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                {results.map((obj) => (
                  <SearchResultRow
                    key={obj.id}
                    object={obj}
                    isSelected={selectedObject?.id === obj.id}
                    onClick={() => setSelectedObject(selectedObject?.id === obj.id ? null : obj)}
                  />
                ))}
              </div>

              {/* Map for selected */}
              {selectedObject && (
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.6rem' }}>
                    <MapPin size={14} color="var(--accent)" />
                    <span style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>
                      Letzte bekannte Position
                    </span>
                  </div>
                  <RoomMap
                    objects={[selectedObject]}
                    onObjectClick={() => {}}
                    selectedObjectId={selectedObject.id}
                  />
                </div>
              )}
            </div>
          )}
        </>
      )}

      {/* Empty state */}
      {!query.trim() && (
        <div className="search-empty animate-fade-in">
          <Package size={48} style={{ opacity: 0.12, marginBottom: '1rem' }} />
          <div style={{ fontSize: '1rem', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>
            Wo hast du etwas verlegt?
          </div>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
            Gib den Namen ein oder klicke auf <Mic size={13} style={{ verticalAlign: 'middle' }} /> um per Sprache zu suchen
          </div>
        </div>
      )}

      <style>{`
        .search-hero {
          margin-bottom: 1rem;
        }

        .search-hero__bar {
          display: flex;
          align-items: center;
          background: var(--surface);
          border: 1px solid var(--border-hover);
          border-radius: var(--radius-lg);
          padding: 0.6rem 1rem;
          gap: 0.75rem;
          transition: border-color var(--transition), box-shadow var(--transition);
        }

        .search-hero__bar:focus-within {
          border-color: var(--accent);
          box-shadow: 0 0 0 2px var(--accent-dim);
        }

        .search-hero__input {
          flex: 1;
          background: none;
          border: none;
          outline: none;
          font-size: 1.1rem;
          color: var(--text);
          caret-color: var(--accent);
        }

        .search-hero__input::placeholder { color: var(--text-muted); }

        .search-hero__mic {
          background: var(--accent-dim);
          border: 1px solid var(--border-hover);
          border-radius: var(--radius-sm);
          color: var(--accent);
          width: 36px;
          height: 36px;
          display: flex;
          align-items: center;
          justify-content: center;
          cursor: pointer;
          transition: all var(--transition);
          flex-shrink: 0;
        }

        .search-hero__mic:hover:not(:disabled) {
          background: var(--accent);
          color: #000;
          box-shadow: 0 0 12px var(--accent-glow);
        }

        .search-hero__hints {
          display: flex;
          gap: 0.4rem;
          flex-wrap: wrap;
          margin-top: 0.6rem;
        }

        .search-hint {
          padding: 0.25rem 0.65rem;
          background: none;
          border: 1px solid var(--border);
          border-radius: 99px;
          font-size: 0.75rem;
          color: var(--text-dim);
          cursor: pointer;
          transition: all var(--transition);
        }

        .search-hint:hover {
          border-color: var(--accent);
          color: var(--accent);
        }

        .search-voice-result {
          background: var(--surface);
          border: 1px solid var(--border-hover);
          border-radius: var(--radius);
          padding: 1rem 1.25rem;
          margin-bottom: 0.5rem;
        }

        .search-voice-result__label {
          display: flex;
          align-items: center;
          gap: 5px;
          font-size: 0.68rem;
          text-transform: uppercase;
          letter-spacing: 0.1em;
          color: var(--accent);
          margin-bottom: 0.5rem;
        }

        .search-voice-result__text {
          font-size: 0.95rem;
          color: var(--text);
          line-height: 1.6;
        }

        .search-empty {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          padding: 4rem 2rem;
          text-align: center;
        }
      `}</style>
    </div>
  )
}

function SearchResultRow({
  object,
  isSelected,
  onClick,
}: {
  object: WhereisObject
  isSelected: boolean
  onClick: () => void
}) {
  const isVisible = object.is_currently_visible
  const lastSeenTs = object.last_observation?.timestamp ?? object.updated_at
  const lastSeen = lastSeenTs
    ? formatDistanceToNow(new Date(lastSeenTs), { addSuffix: true, locale: de })
    : 'unbekannt'
  const obs = object.last_observation
  const hasPos = obs && (obs.position_x != null || obs.bbox_x != null)

  return (
    <button
      className={`search-result${isSelected ? ' search-result--selected' : ''}`}
      onClick={onClick}
    >
      <div className="search-result__icon">
        <Package size={18} color={isVisible ? 'var(--success)' : 'var(--accent)'} />
      </div>

      <div style={{ flex: 1, textAlign: 'left' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: 3 }}>
          <span style={{ fontWeight: 600, color: 'var(--text)' }}>
            {object.user_name || object.auto_label}
          </span>
          {isVisible ? (
            <span className="badge badge--success"><Eye size={10} />Sichtbar</span>
          ) : (
            <span className="badge badge--muted"><EyeOff size={10} />Nicht sichtbar</span>
          )}
        </div>
        <div style={{ display: 'flex', gap: '1rem', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <Clock size={11} />
            {lastSeen}
          </span>
          {hasPos && obs && (
            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <MapPin size={11} />
              ({(obs.position_x ?? obs.bbox_x ?? 0).toFixed(1)}m, {(obs.position_y ?? obs.bbox_y ?? 0).toFixed(1)}m)
            </span>
          )}
        </div>
      </div>

      <style>{`
        .search-result {
          display: flex;
          align-items: center;
          gap: 0.75rem;
          padding: 0.85rem 1rem;
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: var(--radius);
          cursor: pointer;
          transition: all var(--transition);
          width: 100%;
        }

        .search-result:hover {
          border-color: var(--border-hover);
          box-shadow: var(--shadow-accent);
        }

        .search-result--selected {
          border-color: var(--accent) !important;
          background: var(--accent-dim) !important;
        }

        .search-result__icon {
          width: 40px;
          height: 40px;
          background: rgba(255,255,255,0.04);
          border-radius: var(--radius-sm);
          display: flex;
          align-items: center;
          justify-content: center;
          flex-shrink: 0;
        }
      `}</style>
    </button>
  )
}
