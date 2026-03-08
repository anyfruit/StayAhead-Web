import React, { useEffect, useState } from 'react'
import { api } from '../api'

const STAT_CARDS = [
  {
    key: 'total',
    label: 'Total Runs',
    icon: '📦',
    sub: 'all time',
    accent: 'linear-gradient(180deg, #6366f1, #4f46e5)',
  },
  {
    key: 'trains',
    label: 'Training Runs',
    icon: '🧠',
    sub: 'models trained',
    accent: 'linear-gradient(180deg, #2563eb, #1d4ed8)',
  },
  {
    key: 'scores',
    label: 'Scoring Runs',
    icon: '⚡',
    sub: 'snapshots scored',
    accent: 'linear-gradient(180deg, #0ea5e9, #0284c7)',
  },
  {
    key: 'lastRun',
    label: 'Last Run',
    icon: '🕐',
    sub: 'most recent',
    accent: 'linear-gradient(180deg, #10b981, #059669)',
    format: v => v ? new Date(v).toLocaleDateString() : '—',
    small: true,
  },
]

export default function Dashboard() {
  const [stats, setStats] = useState(null)

  useEffect(() => {
    async function load() {
      const h = await api.get('/api/history')
      const runs = h.data.runs || []
      const trains = runs.filter(r => r.kind === 'train')
      const scores = runs.filter(r => r.kind === 'score')
      setStats({
        total: runs.length,
        trains: trains.length,
        scores: scores.length,
        lastRun: runs[0]?.created_at || null,
      })
    }
    load()
  }, [])

  return (
    <div className="page-wrapper">
      {/* Page header */}
      <div style={{ marginBottom: 24 }}>
        <div className="page-title">📊 Dashboard</div>
        <div className="page-subtitle">Upload labeled history to train, then score new snapshots anytime.</div>
      </div>

      {/* Stat cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
          gap: 12,
          marginBottom: 24,
        }}
      >
        {STAT_CARDS.map(card => {
          const rawVal = stats?.[card.key]
          const display = card.format ? card.format(rawVal) : (rawVal ?? '—')
          return (
            <div key={card.key} className="stat-card" style={{ '--stat-accent': card.accent }}>
              <div className="stat-card-head">
                <div className="stat-card-label">{card.label}</div>
                <div className="stat-card-ico">{card.icon}</div>
              </div>
              <div
                className="stat-card-value"
                style={card.small ? { fontSize: 18, fontWeight: 700 } : {}}
              >
                {display}
              </div>
              <div className="stat-card-sub">
                <span className="mini-trend">↗</span>
                {card.sub}
              </div>
            </div>
          )
        })}
      </div>

      {/* Quick start card */}
      <div
        className="content-card card-accent-purple"
        style={{ marginBottom: 16 }}
      >
        <div className="content-card-header">
          🚀 Quick Start
          <span style={{ fontSize: 11, color: 'var(--text-xs)', fontWeight: 400 }}>
            3 steps to get insights
          </span>
        </div>
        <div style={{ padding: '16px 20px' }}>
          <ol style={{
            margin: 0,
            paddingLeft: 20,
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            color: 'var(--text-muted)',
            fontSize: 13,
          }}>
            <li>
              Go to <b style={{ color: 'var(--text)' }}>🧠 Train</b> and upload 1+ labeled CSVs to build your risk model.
            </li>
            <li>
              Go to <b style={{ color: 'var(--text)' }}>⚡ Score</b> and upload an unlabeled snapshot CSV to generate risk scores.
            </li>
            <li>
              Review the action list, charts, and download your output CSVs.
            </li>
          </ol>
        </div>
      </div>

      {/* Info strip */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
        gap: 12,
      }}>
        {[
          {
            icon: '🎯',
            title: 'Risk Scoring',
            desc: 'ML model assigns risk bands to each record based on trained patterns.',
            accent: 'card-accent-blue',
          },
          {
            icon: '📋',
            title: 'Action Lists',
            desc: 'Auto-generates prioritized action items for high-risk employees.',
            accent: 'card-accent-emerald',
          },
          {
            icon: '📈',
            title: 'Visual Analytics',
            desc: 'Charts and breakdowns by department, level, and risk distribution.',
            accent: 'card-accent-amber',
          },
        ].map(item => (
          <div key={item.title} className={`content-card ${item.accent}`} style={{ padding: '16px 18px' }}>
            <div style={{ fontSize: 22, marginBottom: 8 }}>{item.icon}</div>
            <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--text)', marginBottom: 5 }}>
              {item.title}
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.6 }}>
              {item.desc}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
