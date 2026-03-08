import React from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Navbar from './components/Navbar'
import { useAuth } from './context/AuthContext'

import Login from './pages/Login'
import Register from './pages/Register'
import Dashboard from './pages/Dashboard'
import Train from './pages/Train'
import Score from './pages/Score'
import History from './pages/History'

function Protected({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-6 text-slate-700">Loading…</div>
  if (!user) return <Navigate to="/login" replace />
  return children
}

export default function App() {
  return (
    <div className="min-h-screen">
      <Navbar />
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
        <Route path="/train" element={<Protected><Train /></Protected>} />
        <Route path="/score" element={<Protected><Score /></Protected>} />
        <Route path="/history" element={<Protected><History /></Protected>} />

        <Route path="*" element={<div className="p-6">Not found</div>} />
      </Routes>
    </div>
  )
}
