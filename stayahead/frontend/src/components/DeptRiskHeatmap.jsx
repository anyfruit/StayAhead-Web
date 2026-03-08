/**
 * DeptRiskHeatmap — SVG heatmap of departments × risk bands.
 * Inspired by the Province × Category matrix in the Policy Dashboard.
 */
import React, { useState } from 'react'

const BAND_COLORS = {
  High:   { bg: '#fee2e2', text: '#991b1b', hi: '#ef4444' },
  Medium: { bg: '#fef9c3', text: '#92400e', hi: '#f59e0b' },
  Low:    { bg: '#dcfce7', text: '#14532d', hi: '#22c55e' },
}

function heatColor(weight) {
  if (weight === 0) return { bg: '#f8fafc', text: '#cbd5e1' }
  if (weight < 0.2) return { bg: '#dbeafe', text: '#1e40af' }
  if (weight < 0.45) return { bg: '#93c5fd', text: '#1e3a8a' }
  if (weight < 0.70) return { bg: '#3b82f6', text: '#fff' }
  return { bg: '#1d4ed8', text: '#fff' }
}

export default function DeptRiskHeatmap({ data }) {
  const [tip, setTip] = useState(null)

  if (!data || !data.departments?.length) {
    return (
      <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        Not enough data to render heatmap
      </div>
    )
  }

  const { departments, bands, cells, max: maxVal } = data
  const cellMap = {}
  for (const c of cells) cellMap[`${c.dept}|${c.band}`] = c

  return (
    <div style={{ overflowX: 'auto' }}>
      {/* column headers */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 0, marginBottom: 6 }}>
        <div style={{ width: 130, flexShrink: 0 }} />
        {bands.map(band => {
          const bc = BAND_COLORS[band] || {}
          return (
            <div key={band} style={{
              flex: 1,
              minWidth: 70,
              textAlign: 'center',
              fontSize: 11,
              fontWeight: 700,
              color: bc.text,
              background: bc.bg,
              padding: '4px 6px',
              borderRadius: 6,
              margin: '0 3px',
              border: `1px solid ${bc.hi}40`,
            }}>
              {band === 'High' ? '🔴' : band === 'Medium' ? '🟡' : '🟢'} {band}
            </div>
          )
        })}
        <div style={{ width: 60, textAlign: 'center', fontSize: 11, fontWeight: 700, color: 'var(--text-muted)' }}>
          Total
        </div>
      </div>

      {/* rows */}
      {departments.map((dept, ri) => {
        const rowTotal = bands.reduce((sum, b) => sum + (cellMap[`${dept}|${b}`]?.value || 0), 0)
        return (
          <div
            key={dept}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 0,
              padding: '3px 0',
              borderBottom: ri < departments.length - 1 ? '1px solid #f1f5f9' : 'none',
            }}
          >
            {/* dept label */}
            <div style={{
              width: 130,
              flexShrink: 0,
              fontSize: 11,
              fontWeight: 600,
              color: 'var(--text)',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
              paddingRight: 8,
            }} title={dept}>
              {dept}
            </div>

            {/* cells */}
            {bands.map(band => {
              const cell = cellMap[`${dept}|${band}`]
              const v = cell?.value || 0
              const w = maxVal > 0 ? v / maxVal : 0
              const { bg, text } = heatColor(w)
              return (
                <div
                  key={band}
                  style={{
                    flex: 1,
                    minWidth: 70,
                    margin: '0 3px',
                    height: 32,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    background: bg,
                    color: text,
                    fontSize: v > 0 ? 13 : 11,
                    fontWeight: v > 0 ? 700 : 400,
                    borderRadius: 6,
                    cursor: 'default',
                    transition: 'transform .12s, box-shadow .12s',
                    boxShadow: tip?.dept === dept && tip?.band === band ? '0 4px 12px rgba(0,0,0,.15)' : 'none',
                    transform: tip?.dept === dept && tip?.band === band ? 'scale(1.06)' : 'scale(1)',
                  }}
                  onMouseEnter={() => setTip({ dept, band, value: v })}
                  onMouseLeave={() => setTip(null)}
                >
                  {v || '—'}
                </div>
              )
            })}

            {/* row total */}
            <div style={{
              width: 60,
              textAlign: 'center',
              fontSize: 12,
              fontWeight: 700,
              color: 'var(--text)',
            }}>
              <span style={{
                background: '#f1f5f9',
                padding: '2px 8px',
                borderRadius: 6,
                color: 'var(--text)',
              }}>
                {rowTotal}
              </span>
            </div>
          </div>
        )
      })}

      {/* tooltip */}
      {tip && (
        <div style={{
          marginTop: 10,
          fontSize: 11,
          color: 'var(--text-muted)',
          background: '#f8fafc',
          border: '1px solid var(--border)',
          borderRadius: 8,
          padding: '6px 12px',
          display: 'inline-block',
        }}>
          <b style={{ color: 'var(--text)' }}>{tip.dept}</b> — {tip.band} risk:&nbsp;
          <b style={{ color: BAND_COLORS[tip.band]?.text }}>{tip.value} employees</b>
        </div>
      )}
    </div>
  )
}
