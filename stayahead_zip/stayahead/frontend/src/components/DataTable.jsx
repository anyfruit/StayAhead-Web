import React from 'react'

export default function DataTable({ rows, columns, title }) {
  const cols = columns || (rows && rows.length ? Object.keys(rows[0]) : [])

  return (
    <div className="bg-white border rounded-lg overflow-hidden">
      {title ? <div className="px-4 py-3 border-b font-medium">{title}</div> : null}
      <div className="overflow-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-slate-700">
            <tr>
              {cols.map((c) => (
                <th key={c} className="text-left px-3 py-2 whitespace-nowrap">{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(rows || []).map((r, idx) => (
              <tr key={idx} className={idx % 2 === 0 ? 'bg-white' : 'bg-slate-50'}>
                {cols.map((c) => (
                  <td key={c} className="px-3 py-2 whitespace-nowrap">
                    {r?.[c] === null || r?.[c] === undefined ? '' : String(r[c])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
