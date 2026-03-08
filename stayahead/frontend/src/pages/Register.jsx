import React, { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { api } from '../api'

export default function Register() {
  const nav = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setErr(null)
    setLoading(true)
    try {
      await api.post('/api/auth/register', { name, email, password })
      nav('/login')
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-md mt-12">
      <div className="bg-white border rounded-xl p-6">
        <h1 className="text-xl font-semibold">Create account</h1>
        <p className="text-sm text-slate-600 mt-1">Your data stays isolated per user.</p>
        <form className="mt-6 space-y-4" onSubmit={submit}>
          <div>
            <label className="block text-sm font-medium text-slate-700">Name</label>
            <input className="mt-1 w-full rounded-md border-slate-300" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Email</label>
            <input className="mt-1 w-full rounded-md border-slate-300" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Password</label>
            <input type="password" className="mt-1 w-full rounded-md border-slate-300" value={password} onChange={(e) => setPassword(e.target.value)} />
            <div className="text-xs text-slate-500 mt-1">At least 8 characters.</div>
          </div>
          {err ? <div className="text-sm text-red-600">{err}</div> : null}
          <button disabled={loading} className="w-full rounded-md bg-slate-900 text-white py-2 font-medium hover:bg-slate-800 disabled:opacity-60">
            {loading ? 'Creating…' : 'Create account'}
          </button>
        </form>
        <div className="text-sm text-slate-600 mt-4">
          Already have an account? <Link className="text-slate-900 underline" to="/login">Login</Link>
        </div>
      </div>
    </div>
  )
}
