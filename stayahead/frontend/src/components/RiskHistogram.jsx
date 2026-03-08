import React, { useState } from 'react'

/**
 * RiskHistogram — histogram of predicted attrition probability (0-1)
 * data: { labels: ["0.0–0.1",...], values: [N,...] }
 */
export default function RiskHistogram({ data }) {
  const [hover, setHover] = useState(null)

  if (!data?.labels?.length) {
    return (
      <div style={{ padding: '28px 16px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        No histogram data available
      </div>
    )
  }

  const { labels, values } = data
  const maxVal = Math.max(1, ...values)

  // Color each bar: green (low prob) → amber → red (high prob)
  const getBarColor = (idx, total) => {
    const ratio = idx / (total - 1)
    if (ratio < 0.33)  return '#22c55e'   // green
    if (ratio < 0.67)  return '#f59e0b'   // amber
    return '#ef4444'                       // red
  }

  const totalEmp = values.reduce((a, b) => a + b, 0)
  const height = 160

  return (
    <div style={{ padding: '12px 14px' }}>
      <div style={{ position: 'relative', height, display: 'flex', alignItems: 'flex-end', gap: 3 }}>
        {values.map((v, i) => {
          const barH = maxVal > 0 ? Math.round((v / maxVal) * (height - 20)) : 0
          const isHover = hover === i
          return (
            <div
              key={i}
              style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center' }}
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
            >
              {/* Tooltip */}
              {isHover && (
                <div style={{
                  position: 'absolute',
                  bottom: barH + 24,
                  background: '#0f172a',
                  color: '#fff',
                  fontSize: 11,
                  padding: '4px 9px',
                  borderRadius: 7,
                  whiteSpace: 'nowrap',
                  zIndex: 10,
                  pointerEvents: 'none',
                  boxShadow: '0 4px 12px rgba(0,0,0,.25)',
                }}>
                  {labels[i]}: <b>{v}</b> ({totalEmp > 0 ? ((v / totalEmp) * 100).toFixed(1) : 0}%)
                </div>
              )}

              {/* Bar */}
              <div style={{
                width: '100%',
                height: barH,
                background: getBarColor(i, values.length),
                borderRadius: '4px 4px 0 0',
                opacity: isHover ? 1 : 0.82,
                transition: 'height .2s, opacity .12s',
                boxShadow: isHover ? `0 0 8px ${getBarColor(i, values.length)}80` : 'none',
                cursor: 'default',
              }} />
            </div>
          )
        })}

        {/* Baseline */}
        <div style={{
          position: 'absolute',
          bottom: 0, left: 0, right: 0,
          height: 1,
          background: '#e5e7eb',
        }} />
      </div>

      {/* X labels */}
      <div style={{
        display: 'flex',
        marginTop: 5,
        gap: 3,
      }}>
        {labels.map((l, i) => (
          <div key={i} style={{
            flex: 1,
            textAlign: 'center',
            fontSize: 9,
            color: hover === i ? '#1e3a5f' : 'var(--text-xs)',
            fontWeight: hover === i ? 700 : 400,
            overflow: 'hidden',
            lineHeight: 1.3,
          }}>
            {l.split('–')[0]}
          </div>
        ))}
      </div>

      <div style={{ marginTop: 6, fontSize: 10, color: 'var(--text-xs)', textAlign: 'center' }}>
        Distribution of predicted attrition probability (0 = certain stay → 1 = certain leave)
      </div>
    </div>
  )
}
