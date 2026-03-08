import React, { useState } from 'react'

/**
 * RiskDonut — SVG donut chart for risk band distribution
 * data: { High: N, Medium: N, Low: N }
 */
export default function RiskDonut({ data }) {
  const [hover, setHover] = useState(null)

  const BANDS = [
    { key: 'High',   color: '#ef4444', label: '🔴 High Risk' },
    { key: 'Medium', color: '#f59e0b', label: '🟡 Medium Risk' },
    { key: 'Low',    color: '#22c55e', label: '🟢 Low Risk' },
  ]

  const total = BANDS.reduce((s, b) => s + (data?.[b.key] ?? 0), 0)

  if (!data || !total) {
    return (
      <div style={{ padding: '28px 16px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        No risk distribution data
      </div>
    )
  }

  // SVG donut via stroke-dasharray trick
  const R = 52, cx = 70, cy = 70
  const circumference = 2 * Math.PI * R

  let offset = 0
  const slices = BANDS.map(b => {
    const val = data[b.key] ?? 0
    const pct = val / total
    const dash = circumference * pct
    const gap  = circumference - dash
    const slice = { ...b, val, pct, dash, gap, offset }
    offset += dash
    return slice
  })

  const highPct = Math.round(((data['High'] ?? 0) / total) * 100)

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 20, padding: '12px 14px' }}>
      {/* SVG Donut */}
      <div style={{ position: 'relative', flexShrink: 0 }}>
        <svg width={140} height={140} style={{ overflow: 'visible' }}>
          {/* Base ring */}
          <circle cx={cx} cy={cy} r={R} fill="none" stroke="#f1f5f9" strokeWidth={20} />

          {slices.map(s => (
            <circle
              key={s.key}
              cx={cx} cy={cy} r={R}
              fill="none"
              stroke={s.color}
              strokeWidth={hover === s.key ? 24 : 20}
              strokeDasharray={`${s.dash} ${s.gap}`}
              strokeDashoffset={-s.offset}
              strokeLinecap="butt"
              style={{
                transform: 'rotate(-90deg)',
                transformOrigin: `${cx}px ${cy}px`,
                transition: 'stroke-width .14s',
                cursor: 'default',
                opacity: hover && hover !== s.key ? 0.6 : 1,
              }}
              onMouseEnter={() => setHover(s.key)}
              onMouseLeave={() => setHover(null)}
            />
          ))}

          {/* Center text */}
          <text x={cx} y={cy - 6} textAnchor="middle" fontSize={22} fontWeight={800} fill="#0f172a">
            {highPct}%
          </text>
          <text x={cx} y={cy + 12} textAnchor="middle" fontSize={10} fill="#475569">
            High Risk
          </text>
        </svg>
      </div>

      {/* Legend */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10, flex: 1 }}>
        {slices.map(s => {
          const pctStr = (s.pct * 100).toFixed(1)
          return (
            <div
              key={s.key}
              onMouseEnter={() => setHover(s.key)}
              onMouseLeave={() => setHover(null)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                opacity: hover && hover !== s.key ? 0.5 : 1,
                transition: 'opacity .12s',
                cursor: 'default',
              }}
            >
              <div style={{ width: 10, height: 10, borderRadius: 3, background: s.color, flexShrink: 0 }} />
              <div style={{ flex: 1, fontSize: 12, fontWeight: 600, color: 'var(--text)' }}>{s.label}</div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: 14, fontWeight: 800, color: s.color }}>{s.val}</div>
                <div style={{ fontSize: 10, color: 'var(--text-xs)' }}>{pctStr}%</div>
              </div>
            </div>
          )
        })}
        <div style={{ marginTop: 2, fontSize: 10, color: 'var(--text-xs)' }}>
          Total: {total} employees
        </div>
      </div>
    </div>
  )
}
