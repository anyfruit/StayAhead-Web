import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function Navbar() {
  const { user, logout } = useAuth()
  const nav = useNavigate()

  return (
    <header
      style={{
        background: 'linear-gradient(135deg, #0f172a 0%, #1e293b 60%, #0f2552 100%)',
        borderBottom: '1px solid rgba(255,255,255,.06)',
        height: 52,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 20px',
        position: 'sticky',
        top: 0,
        zIndex: 200,
        boxShadow: '0 2px 16px rgba(0,0,0,.25)',
      }}
    >
      {/* Logo */}
      <Link
        to="/"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          textDecoration: 'none',
          color: '#e2e8f0',
          fontWeight: 800,
          fontSize: 16,
          letterSpacing: '-.01em',
        }}
      >
        <span style={{
          background: 'linear-gradient(135deg, #6366f1 0%, #2563eb 70%, #0ea5e9 120%)',
          borderRadius: 8,
          padding: '3px 8px',
          fontSize: 13,
          color: '#fff',
          fontWeight: 800,
        }}>SA</span>
        StayAhead
        <span style={{ fontSize: 11, color: 'rgba(148,163,184,.65)', fontWeight: 400 }}>
          Risk Intelligence
        </span>
      </Link>

      {/* Nav links */}
      {user ? (
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          {[
            { to: '/dashboard', label: '📊 Dashboard' },
            { to: '/train',     label: '🧠 Train' },
            { to: '/score',     label: '⚡ Score' },
            { to: '/history',   label: '🕐 History' },
          ].map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              style={({ isActive }) => ({
                padding: '6px 12px',
                borderRadius: 10,
                fontSize: 13,
                fontWeight: 600,
                textDecoration: 'none',
                color: isActive ? '#fff' : 'rgba(226,232,240,.8)',
                background: isActive ? 'rgba(99,102,241,.25)' : 'transparent',
                border: isActive ? '1px solid rgba(99,102,241,.4)' : '1px solid transparent',
                transition: 'all .14s',
              })}
              onMouseEnter={e => {
                if (!e.currentTarget.style.background.includes('rgba(99,102,241,.25)')) {
                  e.currentTarget.style.background = 'rgba(255,255,255,.08)'
                }
              }}
              onMouseLeave={e => {
                if (!e.currentTarget.style.background.includes('rgba(99,102,241,.25)')) {
                  e.currentTarget.style.background = 'transparent'
                }
              }}
            >
              {label}
            </NavLink>
          ))}

          <div style={{
            marginLeft: 8,
            paddingLeft: 12,
            borderLeft: '1px solid rgba(255,255,255,.1)',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
          }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: 7,
              fontSize: 12,
              color: 'rgba(148,163,184,.9)',
            }}>
              <div style={{
                width: 26,
                height: 26,
                borderRadius: '50%',
                background: 'rgba(99,102,241,.2)',
                border: '1px solid rgba(99,102,241,.35)',
                color: '#a5b4fc',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontWeight: 700,
                fontSize: 11,
              }}>
                {(user.email || user.username || '?')[0].toUpperCase()}
              </div>
              <span style={{
                maxWidth: 140,
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}>
                {user.email || user.username}
              </span>
            </div>

            <button
              onClick={() => { logout(); nav('/login') }}
              style={{
                padding: '5px 13px',
                borderRadius: 10,
                background: 'rgba(30,41,59,.55)',
                border: '1px solid rgba(148,163,184,.25)',
                color: '#cbd5e1',
                fontSize: 12,
                cursor: 'pointer',
                transition: 'all .14s',
              }}
              onMouseEnter={e => { e.currentTarget.style.background = 'rgba(51,65,85,.65)' }}
              onMouseLeave={e => { e.currentTarget.style.background = 'rgba(30,41,59,.55)' }}
            >
              Logout
            </button>
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', gap: 8 }}>
          {[
            { to: '/login',    label: 'Login' },
            { to: '/register', label: 'Register', primary: true },
          ].map(({ to, label, primary }) => (
            <NavLink
              key={to}
              to={to}
              style={{
                padding: '6px 16px',
                borderRadius: 10,
                fontSize: 13,
                fontWeight: 600,
                textDecoration: 'none',
                ...(primary ? {
                  background: 'linear-gradient(135deg, #6366f1 0%, #2563eb 70%, #0ea5e9 120%)',
                  color: '#fff',
                  border: 'none',
                  boxShadow: '0 8px 20px rgba(37,99,235,.2)',
                } : {
                  background: 'rgba(30,41,59,.45)',
                  border: '1px solid rgba(148,163,184,.25)',
                  color: '#cbd5e1',
                }),
              }}
            >
              {label}
            </NavLink>
          ))}
        </div>
      )}
    </header>
  )
}
