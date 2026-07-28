import React from 'react'
import QueryForm from '../components/QueryForm'
import HealthCheck from '../components/HealthCheck'

export default function Home() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2">
        <div className="bg-white p-6 rounded-md shadow-sm">
          <h1 className="text-2xl font-semibold mb-2">NeuroGen Research</h1>
          <p className="text-sm text-slate-500 mb-4">Ask a research question and get synthesized papers, rankings and insights.</p>

          <QueryForm />
        </div>
      </div>

      <aside className="space-y-4">
        <div className="bg-white p-4 rounded-md shadow-sm">
          <h4 className="text-sm font-medium">API Health</h4>
          <div className="mt-3"><HealthCheck /></div>
        </div>

        <div className="bg-white p-4 rounded-md shadow-sm text-sm text-slate-500">
          <strong>Notes:</strong>
          <ul className="list-disc list-inside mt-2">
            <li>Results are processed by the NeuroGen backend.</li>
            <li>For production, set VITE_API_URL to your backend endpoint in Vercel env vars.</li>
          </ul>
        </div>
      </aside>
    </div>
  )
}
