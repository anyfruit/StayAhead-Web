/**
 * RiskHistogram — bar chart for attrition probability distribution.
 * Shows how employees spread across 0–1 probability range.
 */
import React, { useState } from 'react'

export default function RiskHistogram({ data }) {
  const [hovered, setHovered] = useState(null)

  const labels = data?.labels || []
  const values = data?.values || []

  if (!labels.length || values.every(v => v === 0)) {
    return (
      <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        No data
      </div>
    )
  }

  const maxVal = Math.max(...values, 1)

  function binColor(label) {
    const low = parseFloat(label.split('–')[0])
    if (low >= 0.7) return '#ef4444'
    if (low >= 0.5) return '#f59e0b'
    if (low >= 0.3) return '#3b82f6'
    return '#22c55e'
  }

  return (
    <div>
      {/* bars */}
      <div style={{
        display: 'flex',
        alignItems: 'flex-end',
        gap: 4,
        height: 100,
        paddingBottom: 4,
      }}>
        {labels.map((label, i) => {
          const v = values[i]
          const h = maxVal > 0 ? (v / maxVal) * 100 : 0
          const color = binColor(label)
          const isHov = hovered === i

          return (
            <div
              key={label}
              style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', height: '100%', justifyContent: 'flex-end', position: 'relative' }}
              onMouseEnter={() => setHovered(i)}
              onMouseLeave={() => setHovered(null)}
            >
              {isHov && (
                <div style={{
                  position: 'absolute',
                  bottom: 'calc(100% + 4px)',
                  left: '50%',
                  transform: 'translateX(-50%)',
                  background: '#0f172a',
                  color: '#e2e8f0',
                  fontSize: 10,
                  fontWeight: 600,
                  padding: '3px 8px',
                  borderRadius: 6,
                  whiteSpace: 'nowrap',
                  zIndex: 10,
                  pointerEvents: 'none',
                }}>
                  {v} employees
                </div>
              )}
              <div style={{
                width: '100%',
                height: `${h}%`,
                minHeight: v > 0 ? 2 : 0,
                background: isHov
                  ? color
                  : `${color}80`,
                borderRadius: '3px 3px 0 0',
                transition: 'background .14s',
                border: isHov ? `1px solid ${color}` : 'none',
              }} />
            </div>
          )
        })}
      </div>

      {/* x-axis */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        padding: '2px 0',
      }}>
        <span style={{ fontSize: 9, color: 'var(--text-xs)' }}>0.0</span>
        <span style={{ fontSize: 9, color: 'var(--text-xs)' }}>0.5</span>
        <span style={{ fontSize: 9, color: 'var(--text-xs)' }}>1.0</span>
      </div>

      {/* legend */}
      <div style={{
        display: 'flex', gap: 10, marginTop: 8, flexWrap: 'wrap',
      }}>
        {[
          { label: 'Low risk', color: '#22c55e' },
          { label: 'Moderate', color: '#3b82f6' },
          { label: 'Watch', color: '#f59e0b' },
          { label: 'High risk', color: '#ef4444' },
        ].map(l => (
          <div key={l.label} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 10, color: 'var(--text-muted)' }}>
            <div style={{ width: 8, height: 8, borderRadius: 2, background: l.color }} />
            {l.label}
          </div>
        ))}
      </div>
    </div>
  )
}
