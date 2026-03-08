import React, { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../context/AuthContext'

export default function Login() {
  const nav = useNavigate()
  const { refreshMe } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setErr(null)
    setLoading(true)
    try {
      const res = await api.post('/api/auth/login', { email, password })
      localStorage.setItem('token', res.data.access_token)
      await refreshMe()
      nav('/dashboard')
    } catch (e) {
      setErr(e?.response?.data?.detail || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-md mt-12">
      <div className="bg-white border rounded-xl p-6">
        <h1 className="text-xl font-semibold">Login</h1>
        <p className="text-sm text-slate-600 mt-1">Sign in to your StayAhead workspace.</p>
        <form className="mt-6 space-y-4" onSubmit={submit}>
          <div>
            <label className="block text-sm font-medium text-slate-700">Email</label>
            <input className="mt-1 w-full rounded-md border-slate-300" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Password</label>
            <input type="password" className="mt-1 w-full rounded-md border-slate-300" value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          {err ? <div className="text-sm text-red-600">{err}</div> : null}
          <button disabled={loading} className="w-full rounded-md bg-slate-900 text-white py-2 font-medium hover:bg-slate-800 disabled:opacity-60">
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <div className="text-sm text-slate-600 mt-4">
          New here? <Link className="text-slate-900 underline" to="/register">Create an account</Link>
        </div>
      </div>
    </div>
  )
}
