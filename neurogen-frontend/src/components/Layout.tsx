import React from 'react'
import { Link } from 'react-router-dom'

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-white shadow-sm">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3">
            <div className="bg-indigo-600 text-white font-bold rounded-md px-3 py-1">NeuroGen</div>
            <div className="text-slate-700 font-medium">AI Research</div>
          </Link>

          <nav className="flex items-center gap-3">
            <Link to="/" className="text-slate-600 hover:text-slate-900">Home</Link>
            <Link to="/results" className="text-slate-600 hover:text-slate-900">Last Results</Link>
            <a href="#" onClick={(e)=>e.preventDefault()} className="text-slate-500 text-sm">v1.0</a>
          </nav>
        </div>
      </header>

      <main className="flex-1 max-w-5xl mx-auto px-4 py-8">
        {children}
      </main>

      <footer className="bg-white border-t mt-8">
        <div className="max-w-5xl mx-auto px-4 py-4 text-sm text-slate-500">
          © {new Date().getFullYear()} NeuroGen — Built for research automation.
        </div>
      </footer>
    </div>
  )
}
