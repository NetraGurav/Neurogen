// simple API wrapper using fetch, reads VITE_API_URL
const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export type QueryRequest = { query: string; verbose?: boolean }
export type ApiResponse<T = any> = { ok: boolean; status: number; data?: T; error?: any }

async function request<T>(path: string, options: RequestInit = {}): Promise<ApiResponse<T>> {
  const url = `${API_BASE}${path}`
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {})
  }
  const opts = {
    ...options,
    headers
  }
  try {
    const res = await fetch(url, opts)
    const json = await res.json().catch(() => null)
    if (!res.ok) {
      return { ok: false, status: res.status, error: json || { message: res.statusText, detail: res.statusText } }
    }
    return { ok: true, status: res.status, data: json as T }
  } catch (e: any) {
    const errorMessage = e?.message || e?.toString() || 'Network error'
    return { ok: false, status: 0, error: { message: errorMessage, detail: errorMessage } }
  }
}

export async function postQuery(payload: QueryRequest) {
  return request('/api/v1/query', {
    method: 'POST',
    body: JSON.stringify(payload)
  })
}

export async function healthCheck() {
  return request('/api/v1/health', { method: 'GET' })
}

export type PaperChatRequest = {
  paper: any
  question: string
}

export type PaperChatResponse = {
  answer: string
  paper_title: string
  question: string
  timestamp: string
}

export async function chatWithPaper(paper: any, question: string) {
  return request<PaperChatResponse>('/api/v1/chat/paper', {
    method: 'POST',
    body: JSON.stringify({ paper, question })
  })
}