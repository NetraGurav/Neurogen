import React from 'react'
import { useLocation, Link } from 'react-router-dom'
import ResultsView from '../components/ResultsView'
import type { QueryResult } from '../types/api'

export default function Results() {
  const location = useLocation()
  const state = (location.state as any) || {}
  const result: QueryResult | undefined = state.result

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold">Query Results</h2>
          <div className="text-sm text-slate-500">Summary and ranked papers</div>
        </div>
        <div>
          <Link to="/" className="text-indigo-600 underline">Back to query</Link>
        </div>
      </div>

      {!result ? (
        <div className="bg-white p-6 rounded-md shadow-sm">
          <div className="text-sm text-slate-500">No result passed. Run a query from the <Link to="/" className="underline">home</Link> page.</div>
        </div>
      ) : (
        <ResultsView result={result} />
      )}
    </div>
  )
}
