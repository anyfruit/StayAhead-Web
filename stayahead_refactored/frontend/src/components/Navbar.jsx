import { Link } from 'react-router-dom'

export default function Navbar() {
  return (
    <div className="border-b bg-white">
      <div className="mx-auto max-w-6xl px-4 py-3 flex items-center justify-between">
        <Link to="/" className="font-semibold text-slate-900">StayAhead</Link>
        <div className="text-sm text-slate-600">Internal dashboard</div>
      </div>
    </div>
  )
}
