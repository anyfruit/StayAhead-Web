import React from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Navbar from './components/Navbar'

import Clients from './pages/Clients'
import ClientHome from './pages/ClientHome'
import Train from './pages/Train'
import Score from './pages/Score'
import History from './pages/History'

export default function App() {
  return (
    <div className="min-h-screen">
      <Navbar />
      <Routes>
        <Route path="/" element={<Clients />} />

        <Route path="/client/:clientId" element={<ClientHome />} />
        <Route path="/client/:clientId/train" element={<Train />} />
        <Route path="/client/:clientId/score" element={<Score />} />
        <Route path="/client/:clientId/history" element={<History />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  )
}
