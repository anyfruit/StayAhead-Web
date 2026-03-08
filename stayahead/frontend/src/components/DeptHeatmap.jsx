import React, { useState } from 'react'

/**
 * DeptHeatmap — Department × Risk Band heatmap
 * data: { departments: [], bands: [], cells: [{dept, band, value, weight}], max: N }
 */
export default function DeptHeatmap({ data }) {
  const [hover, setHover] = useState(null)

  if (!data || !data.departments?.length) {
    return (
      <div style={{ padding: '28px 16px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        No department data available
      </div>
    )
  }

  const { departments, bands, cells, max: maxVal } = data

  const BAND_COLOR = {
    High:   { base: '#ef4444', text: '#fff' },
    Medium: { base: '#f59e0b', text: '#1a1a1a' },
    Low:    { base: '#22c55e', text: '#fff' },
  }

  const getCell = (dept, band) =>
    cells.find(c => c.dept === dept && c.band === band) || { value: 0, weight: 0 }

  const lerp = (from, to, t) =>
    Math.round(from + (to - from) * t).toString(16).padStart(2, '0')

  // Interpolate from white (#fff) to the band color
  const getCellBg = (band, weight) => {
    if (!weight) return '#f8fafc'
    const { base } = BAND_COLOR[band] || { base: '#6366f1' }
    const r = parseInt(base.slice(1, 3), 16)
    const g = parseInt(base.slice(3, 5), 16)
    const b = parseInt(base.slice(5, 7), 16)
    const t = 0.15 + weight * 0.75
    return `rgba(${r},${g},${b},${t.toFixed(2)})`
  }

  return (
    <div style={{ overflowX: 'auto', padding: '8px 4px' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
        <thead>
          <tr>
            <th style={{ textAlign: 'left', padding: '6px 10px', color: 'var(--text-muted)', fontWeight: 700, width: '40%' }}>
              Department
            </th>
            {bands.map(b => (
              <th key={b} style={{
                textAlign: 'center', padding: '6px 8px',
                color: BAND_COLOR[b]?.base || '#333', fontWeight: 800,
                fontSize: 11, letterSpacing: '.02em',
              }}>
                {b === 'High' ? '🔴' : b === 'Medium' ? '🟡' : '🟢'} {b}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {departments.map(dept => (
            <tr key={dept} style={{ borderTop: '1px solid #f1f5f9' }}>
              <td style={{
                padding: '6px 10px',
                fontWeight: 600,
                color: 'var(--text)',
                fontSize: 12,
                maxWidth: 160,
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}>
                {dept}
              </td>
              {bands.map(band => {
                const cell = getCell(dept, band)
                const isHover = hover?.dept === dept && hover?.band === band
                return (
                  <td
                    key={band}
                    onMouseEnter={() => setHover({ dept, band, value: cell.value })}
                    onMouseLeave={() => setHover(null)}
                    style={{
                      textAlign: 'center',
                      padding: '5px 8px',
                      background: getCellBg(band, cell.weight),
                      fontWeight: cell.value > 0 ? 700 : 400,
                      color: cell.value > 0 ? '#0f172a' : '#cbd5e1',
                      fontSize: 13,
                      cursor: cell.value > 0 ? 'default' : 'default',
                      transition: 'filter .1s',
                      filter: isHover ? 'brightness(0.9)' : 'none',
                      borderRadius: 4,
                      position: 'relative',
                    }}
                  >
                    {cell.value || '—'}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>

      {hover && (
        <div style={{
          marginTop: 8,
          padding: '6px 12px',
          background: '#f8fafc',
          border: '1px solid var(--border)',
          borderRadius: 8,
          fontSize: 12,
          color: 'var(--text-muted)',
        }}>
          <b>{hover.dept}</b> — <b>{hover.band} Risk</b>: {hover.value} employee{hover.value !== 1 ? 's' : ''}
        </div>
      )}
    </div>
  )
}
