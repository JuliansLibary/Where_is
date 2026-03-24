import { useState } from 'react'
import type { WhereisObject } from '../types'

interface Props {
  objects: WhereisObject[]
  roomWidth?: number   // meters
  roomHeight?: number  // meters
  onObjectClick?: (obj: WhereisObject) => void
  selectedObjectId?: number | null
}

const SVG_W = 580
const SVG_H = 380

function worldToSvg(
  worldX: number,
  worldY: number,
  roomW: number,
  roomH: number,
): [number, number] {
  const margin = 36
  const x = margin + (worldX / roomW) * (SVG_W - margin * 2)
  const y = margin + (worldY / roomH) * (SVG_H - margin * 2)
  return [x, y]
}

const LABEL_OFFSET_Y = 14

export default function RoomMap({
  objects,
  roomWidth = 8,
  roomHeight = 6,
  onObjectClick,
  selectedObjectId,
}: Props) {
  const [hovered, setHovered] = useState<number | null>(null)

  // Filter to objects that have position data
  const positioned = objects.filter((o) => {
    const bbox = o.last_observation?.bounding_box
    return bbox && (bbox.world_x != null || bbox.x != null)
  })

  return (
    <div className="room-map">
      <svg
        viewBox={`0 0 ${SVG_W} ${SVG_H}`}
        width="100%"
        height="100%"
        style={{ display: 'block' }}
      >
        {/* Room outline */}
        <rect
          x={36}
          y={36}
          width={SVG_W - 72}
          height={SVG_H - 72}
          rx={8}
          fill="rgba(255,255,255,0.02)"
          stroke="rgba(0,212,255,0.2)"
          strokeWidth={1.5}
          strokeDasharray="6 4"
        />

        {/* Grid */}
        {Array.from({ length: 8 }, (_, i) => (
          <line
            key={`vg${i}`}
            x1={36 + ((SVG_W - 72) / 8) * (i + 1)}
            y1={36}
            x2={36 + ((SVG_W - 72) / 8) * (i + 1)}
            y2={SVG_H - 36}
            stroke="rgba(0,212,255,0.05)"
            strokeWidth={1}
          />
        ))}
        {Array.from({ length: 6 }, (_, i) => (
          <line
            key={`hg${i}`}
            x1={36}
            y1={36 + ((SVG_H - 72) / 6) * (i + 1)}
            x2={SVG_W - 36}
            y2={36 + ((SVG_H - 72) / 6) * (i + 1)}
            stroke="rgba(0,212,255,0.05)"
            strokeWidth={1}
          />
        ))}

        {/* Dimension labels */}
        <text x={SVG_W / 2} y={SVG_H - 8} textAnchor="middle" fill="rgba(0,212,255,0.3)" fontSize={11}>
          {roomWidth} m
        </text>
        <text
          x={16}
          y={SVG_H / 2}
          textAnchor="middle"
          fill="rgba(0,212,255,0.3)"
          fontSize={11}
          transform={`rotate(-90, 16, ${SVG_H / 2})`}
        >
          {roomHeight} m
        </text>

        {/* Object dots */}
        {positioned.map((obj) => {
          const bbox = obj.last_observation!.bounding_box
          const wx = bbox.world_x ?? bbox.x ?? 0
          const wy = bbox.world_y ?? bbox.y ?? 0
          const [sx, sy] = worldToSvg(wx, wy, roomWidth, roomHeight)

          const isVisible = obj.is_currently_visible
          const isSelected = obj.id === selectedObjectId
          const isHovered = obj.id === hovered
          const displayName = obj.name || obj.auto_label

          const dotColor = isVisible ? 'var(--success)' : 'var(--accent)'
          const dotR = isSelected ? 10 : isHovered ? 8 : 6

          return (
            <g
              key={obj.id}
              onClick={() => onObjectClick?.(obj)}
              onMouseEnter={() => setHovered(obj.id)}
              onMouseLeave={() => setHovered(null)}
              style={{ cursor: 'pointer' }}
            >
              {/* Glow ring for visible objects */}
              {isVisible && (
                <>
                  <circle cx={sx} cy={sy} r={dotR + 8} fill="rgba(0,255,136,0.06)" />
                  <circle cx={sx} cy={sy} r={dotR + 4} fill="rgba(0,255,136,0.1)" />
                </>
              )}

              {/* Selection ring */}
              {isSelected && (
                <circle
                  cx={sx}
                  cy={sy}
                  r={dotR + 6}
                  fill="none"
                  stroke="var(--accent)"
                  strokeWidth={1.5}
                  strokeDasharray="4 3"
                />
              )}

              {/* Dot */}
              <circle
                cx={sx}
                cy={sy}
                r={dotR}
                fill={dotColor}
                opacity={isVisible ? 1 : 0.65}
                stroke={isSelected ? 'var(--accent)' : 'rgba(0,0,0,0.4)'}
                strokeWidth={isSelected ? 2 : 1}
              />

              {/* Label */}
              <text
                x={sx}
                y={sy - dotR - LABEL_OFFSET_Y + (isHovered ? -3 : 0)}
                textAnchor="middle"
                fill={isVisible ? 'var(--success)' : 'var(--text)'}
                fontSize={isHovered || isSelected ? 12 : 11}
                fontWeight={isSelected ? '700' : '500'}
                style={{ transition: 'all 0.15s ease', pointerEvents: 'none' }}
              >
                {displayName}
              </text>

              {/* Coords tooltip on hover */}
              {isHovered && (
                <text
                  x={sx}
                  y={sy + dotR + 16}
                  textAnchor="middle"
                  fill="var(--text-dim)"
                  fontSize={10}
                  style={{ pointerEvents: 'none' }}
                >
                  ({wx.toFixed(1)}m, {wy.toFixed(1)}m)
                </text>
              )}
            </g>
          )
        })}

        {/* Empty state */}
        {positioned.length === 0 && (
          <text
            x={SVG_W / 2}
            y={SVG_H / 2}
            textAnchor="middle"
            fill="rgba(0,212,255,0.2)"
            fontSize={14}
          >
            Keine Positionsdaten verfügbar
          </text>
        )}
      </svg>

      <style>{`
        .room-map {
          background: var(--surface-3);
          border: 1px solid var(--border);
          border-radius: var(--radius);
          overflow: hidden;
          width: 100%;
          aspect-ratio: ${SVG_W} / ${SVG_H};
        }
      `}</style>
    </div>
  )
}
