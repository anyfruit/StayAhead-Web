import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'

export default function Clients() {
  const [clients, setClients] = useState([])
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState(null)

  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [creating, setCreating] = useState(false)

  async function load() {
    setLoading(true)
    setErr(null)
    try {
      const res = await api.get('/api/clients')
      setClients(res.data.clients || [])
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Failed to load clients')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  async function createClient() {
    setCreating(true)
    setErr(null)
    try {
      await api.post('/api/clients', { name, slug })
      setName('')
      setSlug('')
      await load()
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Failed to create client')
    } finally {
      setCreating(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-2xl font-semibold text-slate-900">Clients</h1>
      <p className="text-slate-600 mt-1">Select a client to upload data, train, score, and review history.</p>

      <div className="mt-6 bg-white border rounded-xl p-4">
        <div className="font-medium">Add client</div>
        <div className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-3">
          <input
            className="border rounded-md px-3 py-2"
            placeholder="Client name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <input
            className="border rounded-md px-3 py-2"
            placeholder="Client slug (unique, e.g. acme_shanghai)"
            value={slug}
            onChange={(e) => setSlug(e.target.value)}
          />
          <button
            disabled={!name.trim() || !slug.trim() || creating}
            onClick={createClient}
            className="px-4 py-2 rounded-md bg-slate-900 text-white font-medium hover:bg-slate-800 disabled:opacity-60"
          >
            {creating ? 'Creating…' : 'Create'}
          </button>
        </div>
        {err ? <div className="mt-3 text-sm text-red-600">{err}</div> : null}
      </div>

      <div className="mt-6 bg-white border rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b font-medium">Client list</div>
        {loading ? (
          <div className="p-4 text-sm text-slate-600">Loading…</div>
        ) : (
          <div className="divide-y">
            {clients.map((c) => (
              <Link
                key={c.id}
                to={`/client/${c.id}`}
                className="block px-4 py-3 hover:bg-slate-50"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <div className="font-medium text-slate-900">{c.name}</div>
                    <div className="text-sm text-slate-600">slug: <span className="font-mono">{c.slug}</span></div>
                  </div>
                  <div className="text-sm text-slate-500">
                    {c.latest_train?.model_version ? (
                      <div>model: <span className="font-mono">{c.latest_train.model_version}</span></div>
                    ) : (
                      <div>model: —</div>
                    )}
                    <div>last train: {c.latest_train?.created_at ? new Date(c.latest_train.created_at).toLocaleString() : '—'}</div>
                    <div>last score: {c.latest_score?.created_at ? new Date(c.latest_score.created_at).toLocaleString() : '—'}</div>
                  </div>
                </div>
              </Link>
            ))}
            {!clients.length ? <div className="p-4 text-sm text-slate-600">No clients yet.</div> : null}
          </div>
        )}
      </div>
    </div>
  )
}
