import React, { useState } from 'react'

/**
 * FeatureImportanceBar — horizontal bar chart for global feature importance
 * data: [{feature, gain, weight}]  weight 0-1
 */
export default function FeatureImportanceBar({ data = [] }) {
  const [hover, setHover] = useState(null)

  if (!data.length) {
    return (
      <div style={{ padding: '28px 16px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        No feature importance data available
      </div>
    )
  }

  const items = data.slice(0, 12) // top 12

  return (
    <div style={{ padding: '10px 14px', display: 'flex', flexDirection: 'column', gap: 7 }}>
      {items.map((item, i) => (
        <div
          key={i}
          onMouseEnter={() => setHover(i)}
          onMouseLeave={() => setHover(null)}
          style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'default' }}
        >
          {/* Rank */}
          <div style={{
            width: 18,
            textAlign: 'right',
            fontSize: 10,
            color: i < 3 ? '#1e3a5f' : 'var(--text-xs)',
            fontWeight: 700,
            flexShrink: 0,
          }}>
            {i + 1}
          </div>

          {/* Label */}
          <div style={{
            width: 140,
            fontSize: 11,
            fontWeight: i < 3 ? 700 : 500,
            color: hover === i ? '#1e3a5f' : 'var(--text)',
            flexShrink: 0,
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
          }}>
            {i === 0 ? '🥇 ' : i === 1 ? '🥈 ' : i === 2 ? '🥉 ' : ''}
            {item.feature}
          </div>

          {/* Bar track */}
          <div style={{
            flex: 1,
            height: 14,
            background: '#f1f5f9',
            borderRadius: 999,
            overflow: 'hidden',
            position: 'relative',
          }}>
            <div style={{
              width: `${(item.weight * 100).toFixed(1)}%`,
              height: '100%',
              background: `linear-gradient(90deg,
                ${i < 3 ? '#1e3a5f' : '#2563eb'} 0%,
                ${i < 3 ? '#2563eb' : '#60a5fa'} 100%)`,
              borderRadius: 999,
              transition: 'width .3s ease',
              boxShadow: hover === i ? '0 0 6px rgba(37,99,235,.4)' : 'none',
            }} />
          </div>

          {/* Weight label */}
          <div style={{
            width: 38,
            textAlign: 'right',
            fontSize: 10,
            color: 'var(--text-muted)',
            fontWeight: 600,
            flexShrink: 0,
          }}>
            {(item.weight * 100).toFixed(0)}%
          </div>
        </div>
      ))}

      <div style={{ marginTop: 4, fontSize: 10, color: 'var(--text-xs)' }}>
        Relative importance (gain-based, top {items.length} features)
      </div>
    </div>
  )
}
