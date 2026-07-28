"""Pydantic schemas for API request/response models."""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class QueryRequest(BaseModel):
    """Request model for research query."""
    query: str = Field(..., description="Research query text", min_length=1)
    verbose: bool = Field(False, description="Whether to include verbose output")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "What is artificial intelligence?",
                "verbose": False
            }
        }


class PaperReference(BaseModel):
    """Paper reference schema."""
    title: str
    authors: List[str]
    year: Optional[int]
    venue: str
    doi: str
    link: str


class SynthesizedPaper(BaseModel):
    """Synthesized paper schema."""
    title: str
    abstract: str
    introduction: str
    key_findings: str
    applications: str
    references: List[PaperReference]


class RetrievedPaper(BaseModel):
    """Retrieved paper from sources."""
    title: str
    abstract: str
    authors: List[str]
    year: Optional[int]
    venue: str
    doi: str
    link: str
    source: str


class SourceCounts(BaseModel):
    """Paper counts by source."""
    semantic_scholar: int = 0
    arxiv: int = 0
    google_scholar: int = 0


class GenerationResult(BaseModel):
    """Generation agent result."""
    agent: str
    query: str
    retrieved_papers: List[RetrievedPaper]
    paper_count: int
    synthesized_paper: SynthesizedPaper
    sources: SourceCounts


class ReflectionResult(BaseModel):
    """Reflection agent result."""
    agent: str
    review_summary: List[str]
    improved_paper: SynthesizedPaper
    issues_count: int


class RankingScore(BaseModel):
    """Ranking score breakdown."""
    bm25_score: float
    source_score: float
    reflection_penalty: float
    total_score: float


class RankedPaper(BaseModel):
    """Ranked paper result."""
    paper_index: int
    paper: Dict[str, Any]
    bm25_score: float
    source_score: float
    reflection_penalty: float
    total_score: float


class EvaluationMetrics(BaseModel):
    """Evaluation metrics."""
    query_id: int
    query_text: str
    timestamp: str
    papers_retrieved: int
    papers_ranked: int
    avg_total_score: float
    avg_bm25_score: float
    avg_reflection_penalty: float
    avg_source_score: float
    top_score: float


class EvaluationResult(BaseModel):
    """Evaluation agent result."""
    agent: str
    metrics: EvaluationMetrics
    analysis: Dict[str, Any]
    optimization_suggestions: Dict[str, Any]
    current_parameters: Dict[str, Any]


class ProximityResult(BaseModel):
    """Proximity agent result."""
    agent: str
    context: Optional[str]
    similar_queries: List[Dict[str, Any]]


class QueryResponse(BaseModel):
    """Complete query response."""
    query: str
    query_id: int
    proximity: ProximityResult
    generation: GenerationResult
    reflection: ReflectionResult
    ranking: List[RankedPaper]
    evaluation: EvaluationResult
    top_papers: List[RankedPaper]
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str
    detail: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    agents_initialized: bool
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class ConfigUpdateRequest(BaseModel):
    """Request to update configuration."""
    config: Dict[str, Any] = Field(..., description="Configuration updates")
    
    class Config:
        json_schema_extra = {
            "example": {
                "config": {
                    "agents": {
                        "generation": {
                            "timeout_seconds": 15
                        }
                    }
                }
            }
        }


class PaperChatRequest(BaseModel):
    """Request model for chatting with a paper."""
    paper: Dict[str, Any] = Field(..., description="Paper object with title, abstract, authors, etc.")
    question: str = Field(..., description="User's question about the paper", min_length=1)
    
    class Config:
        json_schema_extra = {
            "example": {
                "paper": {
                    "title": "Example Paper Title",
                    "abstract": "This is the abstract of the paper...",
                    "authors": ["Author 1", "Author 2"],
                    "year": 2024,
                    "venue": "Conference Name",
                    "doi": "10.1234/example",
                    "link": "https://example.com/paper",
                    "source": "arXiv"
                },
                "question": "What are the main findings of this paper?"
            }
        }


class PaperChatResponse(BaseModel):
    """Response model for paper chat."""
    answer: str = Field(..., description="LLM-generated answer based on the paper")
    paper_title: str = Field(..., description="Title of the paper that was queried")
    question: str = Field(..., description="The question that was asked")
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())

