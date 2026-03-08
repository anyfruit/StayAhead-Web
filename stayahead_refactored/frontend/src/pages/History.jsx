import React, { useEffect, useState } from 'react'
import { api } from '../api'
import { Link, useParams } from 'react-router-dom'

export default function History() {
  const { clientId } = useParams()
  const [runs, setRuns] = useState([])
  const [selected, setSelected] = useState(null)

  useEffect(() => {
    async function load() {
      const res = await api.get(`/api/clients/${clientId}/history`)
      setRuns(res.data.runs || [])
    }
    load()
  }, [clientId])

  async function openRun(id) {
    const res = await api.get(`/api/clients/${clientId}/history/${id}`)
    setSelected(res.data)
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <Link to={`/client/${clientId}`} className="text-sm text-slate-600 hover:underline">← Back to client</Link>
      <h1 className="text-2xl font-semibold text-slate-900 mt-2">History</h1>
      <p className="text-slate-600 mt-1">Review previous train/score runs for this client.</p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-6">
        <div className="bg-white border rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b font-medium">Runs</div>
          <div className="divide-y">
            {runs.map(r => (
              <button
                key={r.id}
                className="w-full text-left px-4 py-3 hover:bg-slate-50"
                onClick={() => openRun(r.id)}
              >
                <div className="flex items-center justify-between">
                  <div className="font-medium">#{r.id} — {r.run_type} ({r.status})</div>
                  <div className="text-sm text-slate-500">{new Date(r.created_at).toLocaleString()}</div>
                </div>
              </button>
            ))}
            {!runs.length ? <div className="px-4 py-3 text-sm text-slate-600">No runs yet.</div> : null}
          </div>
        </div>

        <div className="bg-white border rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b font-medium">Details</div>
          {selected ? (
            <div className="p-4">
              <div className="text-sm text-slate-600">Run #{selected.id} ({selected.run_type})</div>
              <div className="text-sm text-slate-500">{new Date(selected.created_at).toLocaleString()}</div>

              {selected.run_type === 'train' ? (
                <pre className="mt-3 text-xs overflow-auto bg-slate-50 border rounded p-3">{JSON.stringify(selected.train_meta, null, 2)}</pre>
              ) : (
                <>
                  <pre className="mt-3 text-xs overflow-auto bg-slate-50 border rounded p-3">{JSON.stringify(selected.score_summary, null, 2)}</pre>
                  <div className="mt-3 flex gap-2">
                    {selected.downloads?.action ? (
                      <a className="px-3 py-2 rounded-md bg-slate-100 hover:bg-slate-200 text-sm" href={(import.meta.env.VITE_API_BASE || '') + selected.downloads.action}>
                        Download action
                      </a>
                    ) : null}
                    {selected.downloads?.scored ? (
                      <a className="px-3 py-2 rounded-md bg-slate-100 hover:bg-slate-200 text-sm" href={(import.meta.env.VITE_API_BASE || '') + selected.downloads.scored}>
                        Download scored
                      </a>
                    ) : null}
                  </div>
                </>
              )}
            </div>
          ) : (
            <div className="p-4 text-sm text-slate-600">Click a run to view details.</div>
          )}
        </div>
      </div>
    </div>
  )
}
