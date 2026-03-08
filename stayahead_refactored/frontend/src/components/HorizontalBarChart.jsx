import React from 'react'
import { Bar } from 'react-chartjs-2'
import './charts'

export default function HorizontalBarChart({ title, data }) {
  const labels = data?.labels || []
  const values = data?.values || []

  return (
    <div className="bg-white border rounded-lg p-4">
      <div className="font-medium mb-2">{title}</div>
      <Bar
        data={{
          labels,
          datasets: [
            {
              label: 'Avg preserved value',
              data: values,
              backgroundColor: '#0ea5e9',
            },
          ],
        }}
        options={{
          indexAxis: 'y',
          responsive: true,
          plugins: { legend: { display: false } },
        }}
      />
    </div>
  )
}
