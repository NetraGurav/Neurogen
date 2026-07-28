import React, { useEffect, useState } from 'react'
import { healthCheck } from '../lib/api'
import type { HealthResponse } from '../types/api'

export default function HealthCheck() {
  const [state, setState] = useState<{loading: boolean; data?: HealthResponse; error?: string}>({loading: true})

  useEffect(() => {
    let mounted = true
    healthCheck().then(r => {
      if (!mounted) return
      if (r.ok) setState({loading: false, data: r.data as HealthResponse})
      else setState({loading: false, error: r.error?.message || 'Health check failed' })
    }).catch(err => {
      if (!mounted) return
      console.error(err)
      setState({loading: false, error: 'Unexpected network error' })
    })
    return () => { mounted = false }
  }, [])

  if (state.loading) return <div className="p-4 bg-white rounded shadow-sm">Checking health... <span className="loading-spinner inline-block ml-2" /></div>

  if (state.error) return <div className="p-4 bg-red-50 text-red-700 rounded">{state.error}</div>

  const d = state.data!
  return (
    <div className="p-4 bg-white rounded shadow-sm">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm text-slate-600">Status</div>
          <div className={`mt-1 font-medium ${d.status === 'healthy' ? 'text-emerald-600' : 'text-rose-600'}`}>{d.status}</div>
        </div>

        <div className="text-sm text-slate-500">
          Agents Initialized: {d.agents_initialized ? 'Yes' : 'No'}<br />
          {d.timestamp}
        </div>
      </div>
    </div>
  )
}
