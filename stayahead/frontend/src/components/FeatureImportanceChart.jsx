/**
 * FeatureImportanceChart — horizontal bar chart for global feature importance.
 * Clean design with gradient bars, inspired by Policy Dashboard source bar.
 */
import React, { useState } from 'react'

export default function FeatureImportanceChart({ data = [] }) {
  const [hovered, setHovered] = useState(null)

  if (!data.length) {
    return (
      <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        Feature importance not available
      </div>
    )
  }

  const maxGain = Math.max(...data.map(d => d.gain))

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {data.map((item, i) => {
        const pct = maxGain > 0 ? (item.gain / maxGain) * 100 : 0
        const isHov = hovered === i
        const rank = i + 1

        // color gradient by rank
        const colors = [
          'linear-gradient(90deg, #1e40af, #2563eb)',
          'linear-gradient(90deg, #1d4ed8, #3b82f6)',
          'linear-gradient(90deg, #0369a1, #0ea5e9)',
          'linear-gradient(90deg, #0891b2, #22d3ee)',
        ]
        const barColor = rank <= 3
          ? 'linear-gradient(90deg, #b45309, #f59e0b)'
          : rank <= 7
            ? colors[1]
            : colors[3]

        return (
          <div
            key={item.feature}
            onMouseEnter={() => setHovered(i)}
            onMouseLeave={() => setHovered(null)}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '3px 0',
              cursor: 'default',
            }}
          >
            {/* rank badge */}
            <div style={{
              width: 20,
              height: 20,
              borderRadius: 6,
              background: rank <= 3 ? '#fef3c7' : '#f1f5f9',
              color: rank <= 3 ? '#92400e' : 'var(--text-muted)',
              fontSize: 10,
              fontWeight: 700,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}>
              {rank}
            </div>

            {/* label */}
            <div style={{
              width: 130,
              flexShrink: 0,
              fontSize: 11,
              fontWeight: rank <= 3 ? 700 : 600,
              color: isHov ? 'var(--primary)' : 'var(--text)',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
              transition: 'color .14s',
            }} title={item.feature}>
              {item.feature}
            </div>

            {/* bar track */}
            <div style={{
              flex: 1,
              height: 10,
              background: '#f1f5f9',
              borderRadius: 999,
              overflow: 'hidden',
              position: 'relative',
            }}>
              <div style={{
                width: `${pct}%`,
                height: '100%',
                background: barColor,
                borderRadius: 999,
                transition: 'width .3s ease',
                boxShadow: isHov ? '0 0 6px rgba(37,99,235,.3)' : 'none',
              }} />
            </div>

            {/* value label */}
            <div style={{
              width: 48,
              fontSize: 10,
              fontWeight: 600,
              color: 'var(--text-muted)',
              textAlign: 'right',
              flexShrink: 0,
            }}>
              {item.gain >= 1000
                ? `${(item.gain / 1000).toFixed(1)}k`
                : item.gain >= 1
                  ? item.gain.toFixed(0)
                  : item.gain.toFixed(2)}
            </div>
          </div>
        )
      })}

      <div style={{ fontSize: 10, color: 'var(--text-xs)', marginTop: 4 }}>
        Gain-based importance — higher = feature has more impact on the model's predictions
      </div>
    </div>
  )
}
