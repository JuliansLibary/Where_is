import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { formatDistanceToNow } from 'date-fns'
import { de } from 'date-fns/locale'
import { Package, Search, Eye, EyeOff, X, Clock, Tag, BarChart2 } from 'lucide-react'
import { getObjects, getObject, getObjectObservations } from '../api/client'
import ObjectCard from '../components/ObjectCard'
import type { WhereisObject, ObjectDetail } from '../types'

type Filter = 'all' | 'visible' | string  // string = category name

export default function Inventory() {
  const [activeFilter, setActiveFilter] = useState<Filter>('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const { data: objects = [], isLoading } = useQuery({
    queryKey: ['objects'],
    queryFn: () => getObjects(),
    refetchInterval: 15_000,
  })

  // Derive categories
  const categories = Array.from(
    new Set(objects.map((o: WhereisObject) => o.category?.name).filter(Boolean)),
  ) as string[]

  // Apply filters
  const filtered = objects.filter((o: WhereisObject) => {
    const nameMatch = searchQuery
      ? (o.user_name || o.auto_label || '').toLowerCase().includes(searchQuery.toLowerCase())
      : true
    const filterMatch =
      activeFilter === 'all'
        ? true
        : activeFilter === 'visible'
          ? o.is_currently_visible
          : o.category?.name === activeFilter
    return nameMatch && filterMatch
  })

  return (
    <div className="page">
      <div className="page-header">
        <div className="page-title">
          <Package size={20} color="var(--accent)" />
          <h2>Inventar</h2>
          <span className="badge badge--accent">{objects.length}</span>
        </div>
      </div>

      {/* Search + filters */}
      <div style={{ display: 'flex', gap: '0.75rem', marginBottom: '1.25rem', flexWrap: 'wrap', alignItems: 'center' }}>
        <div style={{ position: 'relative', flex: '1 1 200px' }}>
          <Search size={15} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)', pointerEvents: 'none' }} />
          <input
            className="input"
            style={{ paddingLeft: '2rem' }}
            placeholder="Objekt suchen…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
          <FilterBtn active={activeFilter === 'all'} onClick={() => setActiveFilter('all')}>
            Alle
          </FilterBtn>
          <FilterBtn active={activeFilter === 'visible'} onClick={() => setActiveFilter('visible')}>
            <Eye size={13} />
            Sichtbar
          </FilterBtn>
          {categories.map((cat) => (
            <FilterBtn
              key={cat}
              active={activeFilter === cat}
              onClick={() => setActiveFilter(cat)}
            >
              <Tag size={12} />
              {cat}
            </FilterBtn>
          ))}
        </div>
      </div>

      {/* Results count */}
      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.75rem' }}>
        {filtered.length} von {objects.length} Objekt{objects.length !== 1 ? 'en' : ''}
      </div>

      {/* Grid */}
      {isLoading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: '3rem' }}>
          <div className="spinner" />
        </div>
      ) : filtered.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
          <Package size={40} style={{ opacity: 0.2, marginBottom: '0.75rem' }} />
          <div>Keine Objekte gefunden</div>
        </div>
      ) : (
        <div className="grid-4">
          {filtered.map((obj: WhereisObject) => (
            <ObjectCard
              key={obj.id}
              object={obj}
              onClick={(o) => setSelectedId(o.id)}
            />
          ))}
        </div>
      )}

      {/* Detail modal */}
      {selectedId != null && (
        <ObjectDetailModal
          objectId={selectedId}
          onClose={() => setSelectedId(null)}
        />
      )}

      <style>{`
        .filter-btn {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 0.35rem 0.7rem;
          border-radius: 99px;
          font-size: 0.78rem;
          font-weight: 500;
          cursor: pointer;
          border: 1px solid var(--border);
          background: none;
          color: var(--text-dim);
          transition: all var(--transition);
        }
        .filter-btn:hover { border-color: var(--border-hover); color: var(--text); }
        .filter-btn--active {
          background: var(--accent-dim) !important;
          border-color: var(--accent) !important;
          color: var(--accent) !important;
        }
      `}</style>
    </div>
  )
}

function FilterBtn({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      className={`filter-btn${active ? ' filter-btn--active' : ''}`}
      onClick={onClick}
    >
      {children}
    </button>
  )
}

function ObjectDetailModal({ objectId, onClose }: { objectId: string; onClose: () => void }) {
  const { data: obj, isLoading } = useQuery<ObjectDetail>({
    queryKey: ['object', objectId],
    queryFn: () => getObject(objectId),
  })
  const { data: observations = [] } = useQuery({
    queryKey: ['object-observations', objectId],
    queryFn: () => getObjectObservations(objectId),
    enabled: !!objectId,
  })

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" style={{ maxWidth: '640px' }}>
        {isLoading || !obj ? (
          <div style={{ display: 'flex', justifyContent: 'center', padding: '2rem' }}>
            <div className="spinner" />
          </div>
        ) : (
          <>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.25rem' }}>
              <div>
                <h2 style={{ marginBottom: 4 }}>{obj.user_name || obj.auto_label}</h2>
                {obj.category?.name && (
                  <span className="badge badge--accent">
                    <Tag size={10} />
                    {obj.category.name}
                  </span>
                )}
              </div>
              <button
                onClick={onClose}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-dim)' }}
              >
                <X size={18} />
              </button>
            </div>

            <div className="grid-2" style={{ marginBottom: '1.25rem' }}>
              <div style={{ fontSize: '0.82rem' }}>
                <div style={{ color: 'var(--text-muted)', marginBottom: 3 }}>Status</div>
                {obj.is_currently_visible ? (
                  <span className="badge badge--success"><Eye size={10} />Sichtbar</span>
                ) : (
                  <span className="badge badge--muted"><EyeOff size={10} />Nicht sichtbar</span>
                )}
              </div>
              <div style={{ fontSize: '0.82rem' }}>
                <div style={{ color: 'var(--text-muted)', marginBottom: 3 }}>Erkennungen</div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text)', fontWeight: 600 }}>
                  <BarChart2 size={14} color="var(--accent)" />
                  {obj.observation_count}
                </div>
              </div>
            </div>

            <hr className="divider" />

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
              <Clock size={14} color="var(--accent)" />
              <h3>Erkennungsverlauf</h3>
            </div>

            {observations.length === 0 ? (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Keine Daten vorhanden</div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', maxHeight: '300px', overflowY: 'auto' }}>
                {observations.map((obs) => (
                  <div key={obs.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.5rem 0', borderBottom: '1px solid var(--border)', fontSize: '0.8rem' }}>
                    <div>
                      <div style={{ color: 'var(--text)' }}>
                        {obs.camera_id ? `Kamera ${obs.camera_id.slice(0, 8)}…` : 'Unbekannte Kamera'}
                      </div>
                      <div style={{ color: 'var(--text-muted)', fontSize: '0.72rem' }}>
                        {obs.confidence != null ? `Konfidenz: ${(obs.confidence * 100).toFixed(1)}%` : ''}
                      </div>
                    </div>
                    <div style={{ color: 'var(--text-dim)', textAlign: 'right' }}>
                      <div>{new Date(obs.timestamp).toLocaleTimeString('de-DE')}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        {formatDistanceToNow(new Date(obs.timestamp), { addSuffix: true, locale: de })}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
