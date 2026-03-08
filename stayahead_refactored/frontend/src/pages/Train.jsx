import React, { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import FileDropZone from '../components/FileDropZone'

export default function Train() {
  const { clientId } = useParams()
  const [files, setFiles] = useState([])
  const [meta, setMeta] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(false)

  async function train() {
    setErr(null)
    setMeta(null)
    setLoading(true)

    try {
      const form = new FormData()
      for (const f of files) form.append('files', f)

      const res = await api.post(`/api/clients/${clientId}/train/upload`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setMeta(res.data)
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Training failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <Link to={`/client/${clientId}`} className="text-sm text-slate-600 hover:underline">← Back to client</Link>
      <h1 className="text-2xl font-semibold text-slate-900 mt-2">Train</h1>
      <p className="text-slate-600 mt-1">Upload one or more labeled snapshots (CSV or Excel). The system will retrain using all labeled history for this client.</p>

      <div className="mt-6">
        <FileDropZone multiple onFiles={(fs) => setFiles(fs)} />
        <div className="mt-3 text-sm text-slate-600">
          Selected: {files.length ? files.map(f => f.name).join(', ') : 'None'}
        </div>
      </div>

      <div className="mt-4">
        <button
          disabled={!files.length || loading}
          onClick={train}
          className="px-4 py-2 rounded-md bg-slate-900 text-white font-medium hover:bg-slate-800 disabled:opacity-60"
        >
          {loading ? 'Training…' : 'Train'}
        </button>
      </div>

      {err ? <div className="mt-4 text-sm text-red-600">{err}</div> : null}

      {meta ? (
        <div className="mt-6 bg-white border rounded-xl p-4">
          <div className="font-medium">Training result</div>
          <pre className="mt-2 text-xs overflow-auto bg-slate-50 border rounded p-3">{JSON.stringify(meta, null, 2)}</pre>
        </div>
      ) : null}
    </div>
  )
}
