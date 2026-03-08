/**
 * WordCloud — CSS-based word cloud inspired by Policy Dashboard keyword-cloud.
 * Each word's font-size + opacity are proportional to its weight (0–1).
 */
import React, { useState } from 'react'

const COLORS = [
  '#1e40af', '#1d4ed8', '#2563eb', '#3b82f6',
  '#0369a1', '#0284c7', '#0ea5e9', '#0891b2',
  '#b45309', '#d97706', '#f59e0b', '#6d28d9',
]

function pickColor(text) {
  let h = 0
  for (let i = 0; i < text.length; i++) h = text.charCodeAt(i) + ((h << 5) - h)
  return COLORS[Math.abs(h) % COLORS.length]
}

export default function WordCloud({ data = [] }) {
  const [hovered, setHovered] = useState(null)

  if (!data.length) {
    return (
      <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        No driver data available
      </div>
    )
  }

  const maxVal = Math.max(...data.map(d => d.value))

  return (
    <div>
      {/* legend */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12,
        fontSize: 11, color: 'var(--text-xs)',
      }}>
        <span style={{
          width: 10, height: 10, borderRadius: '50%',
          background: 'var(--primary)', display: 'inline-block',
        }} />
        Larger = appears more frequently as a departure driver
      </div>

      {/* word cloud */}
      <div style={{
        display: 'flex',
        flexWrap: 'wrap',
        gap: '6px 8px',
        alignItems: 'center',
        padding: '4px 0',
        minHeight: 80,
      }}>
        {data.map((item) => {
          const size = 11 + Math.round(item.weight * 16)   // 11px – 27px
          const opacity = 0.55 + item.weight * 0.45
          const color = pickColor(item.text)
          const isHovered = hovered === item.text
          const freq = item.value
          const pct = maxVal > 0 ? Math.round((freq / maxVal) * 100) : 0

          return (
            <div
              key={item.text}
              onMouseEnter={() => setHovered(item.text)}
              onMouseLeave={() => setHovered(null)}
              style={{
                position: 'relative',
                display: 'inline-flex',
                alignItems: 'center',
                padding: '3px 10px',
                borderRadius: 999,
                background: isHovered ? color : `${color}18`,
                border: `1px solid ${color}40`,
                fontSize: size,
                fontWeight: item.weight > 0.6 ? 700 : item.weight > 0.3 ? 600 : 400,
                color: isHovered ? '#fff' : color,
                opacity,
                cursor: 'default',
                transition: 'all .15s ease',
                userSelect: 'none',
                boxShadow: isHovered ? `0 4px 12px ${color}35` : 'none',
              }}
            >
              {item.text}
              {isHovered && (
                <span style={{
                  position: 'absolute',
                  bottom: 'calc(100% + 6px)',
                  left: '50%',
                  transform: 'translateX(-50%)',
                  background: '#0f172a',
                  color: '#e2e8f0',
                  fontSize: 11,
                  fontWeight: 600,
                  padding: '4px 10px',
                  borderRadius: 8,
                  whiteSpace: 'nowrap',
                  boxShadow: '0 4px 12px rgba(0,0,0,.2)',
                  zIndex: 10,
                  pointerEvents: 'none',
                }}>
                  {freq} employees · {pct}% of max
                </span>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
