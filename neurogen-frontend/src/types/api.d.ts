export interface HealthResponse {
  status: string
  agents_initialized: boolean
  timestamp: string
}

export interface Paper {
  title?: string
  authors?: string[] | any
  year?: string | number
  venue?: string
  link?: string
  doi?: string
  abstract?: string
  source?: string
}

export interface QueryResult {
  query: string
  query_id?: string
  generation?: {
    paper_count?: number
    synthesized_paper?: any
    retrieved_papers?: Paper[]
  }
  ranking?: any[]
  top_papers?: any[]
  reflection?: any
  evaluation?: any
}
