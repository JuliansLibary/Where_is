import { formatDistanceToNow } from 'date-fns'
import { de } from 'date-fns/locale'
import { Package, Eye, EyeOff, Tag } from 'lucide-react'
import type { WhereisObject } from '../types'

interface Props {
  object: WhereisObject
  onClick?: (obj: WhereisObject) => void
  compact?: boolean
}

const CATEGORY_COLORS: Record<string, string> = {
  keys: '#ffaa00',
  phone: '#00d4ff',
  glasses: '#00ff88',
  bag: '#ff8800',
  wallet: '#cc88ff',
  remote: '#ff4466',
  default: '#7a7a9d',
}

function categoryColor(name?: string): string {
  if (!name) return CATEGORY_COLORS.default
  const lower = name.toLowerCase()
  for (const [key, color] of Object.entries(CATEGORY_COLORS)) {
    if (lower.includes(key)) return color
  }
  return CATEGORY_COLORS.default
}

export default function ObjectCard({ object, onClick, compact = false }: Props) {
  const displayName = object.user_name || object.auto_label
  const catName = object.category?.name
  const color = categoryColor(catName)
  const isVisible = object.is_currently_visible

  const lastSeenTs = object.last_observation?.timestamp ?? object.updated_at
  const lastSeen = lastSeenTs
    ? formatDistanceToNow(new Date(lastSeenTs), { addSuffix: true, locale: de })
    : 'unbekannt'

  return (
    <div
      className={`obj-card card card--interactive${isVisible ? ' obj-card--visible' : ''}`}
      onClick={() => onClick?.(object)}
      style={{ '--cat-color': color } as React.CSSProperties}
    >
      {/* Accent bar */}
      <div className="obj-card__bar" />

      <div className="obj-card__header">
        <div className="obj-card__icon">
          <Package size={16} color={color} />
        </div>
        <div className="obj-card__vis">
          {isVisible ? (
            <span className="badge badge--success">
              <Eye size={10} />
              Sichtbar
            </span>
          ) : (
            <span className="badge badge--muted">
              <EyeOff size={10} />
              Nicht sichtbar
            </span>
          )}
        </div>
      </div>

      <div className="obj-card__name">{displayName}</div>

      {!compact && (
        <div className="obj-card__meta">
          {catName && (
            <span className="obj-card__cat">
              <Tag size={11} />
              {catName}
            </span>
          )}
          <span className="obj-card__time">Zuletzt: {lastSeen}</span>
        </div>
      )}

      {!compact && (
        <div className="obj-card__count">{object.observation_count} Erkennungen</div>
      )}

      <style>{`
        .obj-card {
          position: relative;
          overflow: hidden;
          padding: 1rem 1rem 0.9rem;
          display: flex;
          flex-direction: column;
          gap: 0.4rem;
        }

        .obj-card--visible {
          border-color: rgba(0, 255, 136, 0.25) !important;
        }

        .obj-card--visible:hover {
          border-color: rgba(0, 255, 136, 0.5) !important;
          box-shadow: 0 0 20px rgba(0, 255, 136, 0.1) !important;
        }

        .obj-card__bar {
          position: absolute;
          top: 0;
          left: 0;
          width: 3px;
          height: 100%;
          background: var(--cat-color, var(--accent));
          opacity: 0.7;
        }

        .obj-card__header {
          display: flex;
          align-items: center;
          justify-content: space-between;
        }

        .obj-card__icon {
          width: 30px;
          height: 30px;
          background: rgba(255,255,255,0.05);
          border-radius: var(--radius-sm);
          display: flex;
          align-items: center;
          justify-content: center;
        }

        .obj-card__name {
          font-weight: 600;
          font-size: 0.92rem;
          color: var(--text);
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }

        .obj-card__meta {
          display: flex;
          flex-direction: column;
          gap: 2px;
        }

        .obj-card__cat {
          display: flex;
          align-items: center;
          gap: 4px;
          font-size: 0.75rem;
          color: var(--cat-color, var(--accent));
        }

        .obj-card__time {
          font-size: 0.72rem;
          color: var(--text-muted);
        }

        .obj-card__count {
          font-size: 0.7rem;
          color: var(--text-muted);
          margin-top: 2px;
        }
      `}</style>
    </div>
  )
}
