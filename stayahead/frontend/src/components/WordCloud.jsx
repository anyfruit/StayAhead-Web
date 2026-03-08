import React, { useMemo } from 'react'

/**
 * WordCloud — driver frequency word cloud
 * data: [{text, value, weight}]  weight 0-1
 */
export default function WordCloud({ data = [] }) {
  if (!data.length) {
    return (
      <div style={{ padding: '28px 16px', textAlign: 'center', color: 'var(--text-xs)', fontSize: 12 }}>
        No driver data available
      </div>
    )
  }

  // Color palette: navy → yellow (brand)
  const getColor = (weight) => {
    if (weight >= 0.75) return '#1e3a5f'      // dark navy (highest freq)
    if (weight >= 0.5)  return '#2563eb'      // blue
    if (weight >= 0.25) return '#d4a017'      // gold/amber
    return '#94a3b8'                          // muted (lowest)
  }

  const getFontSize = (weight) => {
    const min = 11, max = 32
    return Math.round(min + weight * (max - min))
  }

  // Shuffle so it doesn't always look the same
  const sorted = useMemo(() => {
    return [...data].sort(() => Math.random() - 0.5)
  }, [data])

  return (
    <div style={{
      display: 'flex',
      flexWrap: 'wrap',
      gap: '8px 10px',
      padding: '16px',
      alignItems: 'center',
      justifyContent: 'center',
      minHeight: 140,
    }}>
      {sorted.map((item, i) => (
        <div
          key={i}
          title={`"${item.text}" — appeared in ${item.value} employee(s)`}
          style={{
            fontSize: getFontSize(item.weight),
            color: getColor(item.weight),
            fontWeight: item.weight >= 0.5 ? 700 : item.weight >= 0.25 ? 600 : 500,
            lineHeight: 1.3,
            cursor: 'default',
            padding: '2px 4px',
            borderRadius: 4,
            background: item.weight >= 0.75 ? 'rgba(30,58,95,.08)' : 'transparent',
            transition: 'transform .12s',
          }}
          onMouseEnter={e => { e.currentTarget.style.transform = 'scale(1.12)' }}
          onMouseLeave={e => { e.currentTarget.style.transform = 'scale(1)' }}
        >
          {item.text}
        </div>
      ))}
    </div>
  )
}
