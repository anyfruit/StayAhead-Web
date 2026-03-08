import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function Navbar() {
  const { user, logout } = useAuth()
  const nav = useNavigate()

  const item = ({ isActive }) =>
    `px-3 py-2 rounded-md text-sm font-medium ${isActive ? 'bg-slate-900 text-white' : 'text-slate-700 hover:bg-slate-200'}`

  return (
    <div className="border-b bg-white">
      <div className="mx-auto max-w-6xl px-4 py-3 flex items-center justify-between">
        <Link to="/" className="font-semibold text-slate-900">StayAhead</Link>
        {user ? (
          <div className="flex items-center gap-2">
            <NavLink to="/dashboard" className={item}>Dashboard</NavLink>
            <NavLink to="/train" className={item}>Train</NavLink>
            <NavLink to="/score" className={item}>Score</NavLink>
            <NavLink to="/history" className={item}>History</NavLink>
            <div className="ml-3 text-sm text-slate-600">{user.email}</div>
            <button
              className="ml-2 px-3 py-2 rounded-md text-sm font-medium bg-slate-100 hover:bg-slate-200"
              onClick={() => {
                logout()
                nav('/login')
              }}
            >
              Logout
            </button>
          </div>
        ) : (
          <div className="flex gap-2">
            <NavLink to="/login" className={item}>Login</NavLink>
            <NavLink to="/register" className={item}>Register</NavLink>
          </div>
        )}
      </div>
    </div>
  )
}
