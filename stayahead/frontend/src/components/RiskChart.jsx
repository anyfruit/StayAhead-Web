import React from 'react'
import { Bar } from 'react-chartjs-2'
import './charts'

export default function RiskChart({ data }) {
  const labels = data?.labels || []
  const values = data?.values || []

  return (
    <div className="bg-white border rounded-lg p-4">
      <div className="font-medium mb-2">Risk band distribution</div>
      <Bar
        data={{
          labels,
          datasets: [
            {
              label: 'Employees',
              data: values,
              backgroundColor: ['#ef4444', '#f59e0b', '#10b981'],
            },
          ],
        }}
        options={{
          responsive: true,
          plugins: { legend: { display: false } },
        }}
      />
    </div>
  )
}
