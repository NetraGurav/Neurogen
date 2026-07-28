import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'

export default function QueryForm() {
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim()) return

    setLoading(true)

    try {
      const response = await fetch(`${import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'}/api/v1/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query, verbose: false })
      })

      if (!response.ok) {
        const errText = await response.text()
        throw new Error(errText)
      }

      const result = await response.json()

      // Navigate to results page and pass the result
      navigate('/results', { state: { result } })

    } catch (err: any) {
      console.error('Error fetching research:', err)
      alert('Failed to fetch research results. See console for details.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <input
        type="text"
        value={query}
        onChange={e => setQuery(e.target.value)}
        placeholder="Enter your research question..."
        className="w-full p-2 border border-slate-300 rounded-md"
      />
      <button
        type="submit"
        disabled={loading}
        className="bg-indigo-600 text-white px-4 py-2 rounded-md hover:bg-indigo-700 disabled:opacity-50"
      >
        {loading ? 'Fetching...' : 'Submit'}
      </button>
    </form>
  )
}
