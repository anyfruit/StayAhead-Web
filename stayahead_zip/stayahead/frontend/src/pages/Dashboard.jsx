import React, { useEffect, useState } from 'react'
import { api } from '../api'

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
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-2xl font-semibold text-slate-900">Dashboard</h1>
      <p className="text-slate-600 mt-1">Upload labeled history to train, then score new snapshots anytime.</p>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mt-6">
        <Card title="Total runs" value={stats?.total ?? '—'} />
        <Card title="Training runs" value={stats?.trains ?? '—'} />
        <Card title="Scoring runs" value={stats?.scores ?? '—'} />
        <Card title="Last run" value={stats?.lastRun ? new Date(stats.lastRun).toLocaleString() : '—'} />
      </div>

      <div className="mt-8 bg-white border rounded-xl p-6">
        <h2 className="font-medium">Quick start</h2>
        <ol className="list-decimal ml-5 mt-2 text-slate-700 space-y-1">
          <li>Go to <b>Train</b> and upload 1+ labeled CSVs.</li>
          <li>Then go to <b>Score</b> and upload an unlabeled snapshot CSV.</li>
          <li>Review action list, charts, and download the outputs.</li>
        </ol>
      </div>
    </div>
  )
}

function Card({ title, value }) {
  return (
    <div className="bg-white border rounded-xl p-4">
      <div className="text-sm text-slate-600">{title}</div>
      <div className="text-2xl font-semibold text-slate-900 mt-1">{value}</div>
    </div>
  )
}
