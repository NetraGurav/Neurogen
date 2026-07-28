import React, { useState } from 'react'
import type { QueryResult, Paper } from '../types/api'
import PaperChat from './PaperChat'

function PaperCard({ paper, idx = 0 }: { paper: any; idx?: number }) {
  const [isChatOpen, setIsChatOpen] = useState(false)
  
  // Handle nested paper structure (e.g., { paper: {...} })
  const actualPaper = paper?.paper || paper
  
  const title = actualPaper?.synthesized_paper?.title || actualPaper?.title || 'Untitled'
  const authors = actualPaper?.authors || actualPaper?.synthesized_paper?.authors || []
  const abstract = actualPaper?.synthesized_paper?.abstract || actualPaper?.abstract || ''
  
  // Normalize paper data for chat
  const chatPaper: Paper = {
    title: actualPaper?.synthesized_paper?.title || actualPaper?.title || title,
    authors: actualPaper?.authors || actualPaper?.synthesized_paper?.authors || authors,
    abstract: actualPaper?.synthesized_paper?.abstract || actualPaper?.abstract || abstract,
    year: actualPaper?.year || actualPaper?.synthesized_paper?.year,
    venue: actualPaper?.venue || actualPaper?.source,
    doi: actualPaper?.doi || '',
    link: actualPaper?.link || '',
    source: actualPaper?.source || ''
  }

  return (
    <>
      <div className="p-4 border rounded-md bg-white">
        <div className="flex items-start justify-between">
          <div>
            <div className="font-semibold">{idx > 0 ? `${idx}. ${title}` : title}</div>
            {authors?.length ? <div className="text-sm text-slate-500 mt-1">{Array.isArray(authors) ? authors.slice(0,5).join(', ') : String(authors)}</div> : null}
          </div>
          <div className="text-sm text-slate-400">{actualPaper?.venue || actualPaper?.source}</div>
        </div>
        {abstract ? (
          <div className="mt-3 text-sm text-slate-700">
            {abstract.slice(0, 400)}{abstract.length > 400 ? '...' : ''}
          </div>
        ) : null}
        <div className="mt-3 flex items-center gap-3">
          <button
            onClick={() => setIsChatOpen(true)}
            className="bg-indigo-600 text-white px-4 py-1.5 rounded-md text-xs hover:bg-indigo-700 transition-colors"
          >
            💬 Chat with Paper
          </button>
          {actualPaper?.link ? (
            <a href={actualPaper.link} target="_blank" rel="noreferrer" className="text-xs text-slate-500 underline hover:text-slate-700">
              Open
            </a>
          ) : null}
          {actualPaper?.doi ? <span className="text-xs text-slate-500">DOI: {actualPaper.doi}</span> : null}
        </div>
      </div>
      <PaperChat
        paper={chatPaper}
        isOpen={isChatOpen}
        onClose={() => setIsChatOpen(false)}
      />
    </>
  )
}

export default function ResultsView({ result }: { result: QueryResult }) {
  if (!result) return <div>No result data available</div>

  const synthesized = result.generation?.synthesized_paper
  const topPapers = result.top_papers || result.ranking || []
  const retrieved = result.generation?.retrieved_papers || []

  return (
    <div className="space-y-6">
      <section className="bg-white p-4 rounded-md shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-xl font-semibold">{synthesized?.title || `Results for: ${result.query}`}</h2>
            {synthesized?.authors && <div className="text-sm text-slate-500 mt-1">{Array.isArray(synthesized.authors) ? synthesized.authors.join(', ') : synthesized.authors}</div>}
          </div>
          <div className="text-sm text-slate-500">
            Papers Retrieved: {result.generation?.paper_count ?? retrieved.length}
          </div>
        </div>

        {synthesized?.abstract ? (
          <div className="mt-4 text-sm text-slate-700">
            <strong>Synthesized Summary:</strong>
            <div className="mt-2">{synthesized.abstract}</div>
          </div>
        ) : null}
      </section>

      <section>
        <h3 className="text-lg font-medium mb-3">Top Papers</h3>
        <div className="grid grid-cols-1 gap-3">
          {topPapers.length ? topPapers.slice(0, 6).map((p: any, i: number) => <PaperCard key={i} paper={p.paper || p} idx={i+1} />) : <div className="text-sm text-slate-500">No top papers.</div>}
        </div>
      </section>

      <section>
        <h3 className="text-lg font-medium mb-3">All Retrieved Papers</h3>
        <div className="space-y-3">
          {retrieved.length ? retrieved.map((p, i) => <PaperCard key={i} paper={p} idx={i+1} />) : <div className="text-sm text-slate-500">No papers retrieved.</div>}
        </div>
      </section>
    </div>
  )
}
