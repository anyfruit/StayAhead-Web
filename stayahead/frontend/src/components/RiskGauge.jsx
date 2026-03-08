/**
 * RiskGauge — SVG semicircle gauge showing overall attrition risk %.
 * Inspired by Policy Dashboard's StatusRing chart.
 */
import React from 'react'

function polarToXY(cx, cy, r, angleDeg) {
  const rad = ((angleDeg - 90) * Math.PI) / 180
  return {
    x: cx + r * Math.cos(rad),
    y: cy + r * Math.sin(rad),
  }
}

function arcPath(cx, cy, r, startDeg, endDeg) {
  const s = polarToXY(cx, cy, r, startDeg)
  const e = polarToXY(cx, cy, r, endDeg)
  const large = endDeg - startDeg > 180 ? 1 : 0
  return `M ${s.x} ${s.y} A ${r} ${r} 0 ${large} 1 ${e.x} ${e.y}`
}

export default function RiskGauge({ summary }) {
  const pct = summary?.high_risk_pct ?? 0
  const total = summary?.total_employees ?? 0
  const highCount = summary?.high_risk_count ?? 0
  const avgProb = summary?.avg_attrition_prob ?? 0

  // semicircle: -90° to 90° (top half)
  const START = -90
  const END = 90
  const RANGE = END - START
  const fillEnd = START + (pct / 100) * RANGE

  const CX = 100, CY = 100, R = 70, STROKE = 12
  const trackR = R

  // risk level colors
  let riskColor, riskLabel, riskBg
  if (pct >= 30) {
    riskColor = '#ef4444'; riskLabel = 'High Risk'; riskBg = '#fef2f2'
  } else if (pct >= 15) {
    riskColor = '#f59e0b'; riskLabel = 'Moderate Risk'; riskBg = '#fffbeb'
  } else {
    riskColor = '#22c55e'; riskLabel = 'Low Risk'; riskBg = '#f0fdf4'
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 20 }}>
      {/* SVG gauge */}
      <div style={{ flexShrink: 0 }}>
        <svg width={200} height={120} viewBox="0 0 200 120">
          {/* track arc */}
          <path
            d={arcPath(CX, CY, trackR, START, END)}
            fill="none"
            stroke="#f1f5f9"
            strokeWidth={STROKE}
            strokeLinecap="round"
          />
          {/* fill arc */}
          {pct > 0 && (
            <path
              d={arcPath(CX, CY, trackR, START, fillEnd)}
              fill="none"
              stroke={riskColor}
              strokeWidth={STROKE}
              strokeLinecap="round"
            />
          )}
          {/* tick marks at 15% and 30% */}
          {[15, 30].map(tick => {
            const angle = START + (tick / 100) * RANGE
            const inner = polarToXY(CX, CY, trackR - STROKE / 2 - 2, angle)
            const outer = polarToXY(CX, CY, trackR + STROKE / 2 + 2, angle)
            return (
              <line
                key={tick}
                x1={inner.x} y1={inner.y}
                x2={outer.x} y2={outer.y}
                stroke="#e2e8f0"
                strokeWidth={1.5}
              />
            )
          })}
          {/* center percentage text */}
          <text
            x={CX}
            y={CY + 8}
            textAnchor="middle"
            style={{ fontSize: 26, fontWeight: 800, fill: riskColor, fontFamily: 'inherit' }}
          >
            {pct.toFixed(1)}%
          </text>
          <text
            x={CX}
            y={CY + 24}
            textAnchor="middle"
            style={{ fontSize: 9, fontWeight: 600, fill: '#94a3b8', fontFamily: 'inherit' }}
          >
            HIGH RISK
          </text>
          {/* axis labels */}
          <text x={30} y={CY + 14} textAnchor="middle"
            style={{ fontSize: 8, fill: '#94a3b8', fontFamily: 'inherit' }}>0%</text>
          <text x={CX} y={28} textAnchor="middle"
            style={{ fontSize: 8, fill: '#94a3b8', fontFamily: 'inherit' }}>50%</text>
          <text x={170} y={CY + 14} textAnchor="middle"
            style={{ fontSize: 8, fill: '#94a3b8', fontFamily: 'inherit' }}>100%</text>
        </svg>
      </div>

      {/* stats */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {/* risk badge */}
        <div style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          padding: '4px 12px',
          borderRadius: 999,
          background: riskBg,
          border: `1px solid ${riskColor}40`,
          fontSize: 12,
          fontWeight: 700,
          color: riskColor,
        }}>
          {pct >= 30 ? '🔴' : pct >= 15 ? '🟡' : '🟢'} {riskLabel}
        </div>

        {[
          { label: 'Total employees', value: total.toLocaleString() },
          { label: 'High-risk employees', value: highCount.toLocaleString(), color: '#ef4444' },
          { label: 'Avg attrition probability', value: `${(avgProb * 100).toFixed(1)}%`, color: '#1e40af' },
        ].map(row => (
          <div key={row.label} style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <div style={{ fontSize: 10, color: 'var(--text-xs)', fontWeight: 600 }}>
              {row.label}
            </div>
            <div style={{ fontSize: 18, fontWeight: 800, color: row.color || 'var(--text)', letterSpacing: '-0.02em' }}>
              {row.value}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
