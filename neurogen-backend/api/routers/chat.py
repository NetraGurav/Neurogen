"""Chat API routes for paper-specific Q&A with RAG using FAISS."""
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, List, Optional
import requests
import re
import os
import json
import hashlib
import pickle
import numpy as np
from pathlib import Path
from api.schemas import (
    PaperChatRequest,
    PaperChatResponse,
    ErrorResponse
)
from api.dependencies import get_orchestrator_from_env
from orchestrator import Orchestrator

# Try to import embedding and FAISS libraries
try:
    from sentence_transformers import SentenceTransformer
    import faiss
    EMBEDDINGS_AVAILABLE = True
except ImportError:
    EMBEDDINGS_AVAILABLE = False
    SentenceTransformer = None
    faiss = None

# Try to import PDF extraction libraries
try:
    import PyPDF2
    PDF_EXTRACTION_AVAILABLE = True
except ImportError:
    PDF_EXTRACTION_AVAILABLE = False
    PyPDF2 = None

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    fitz = None

# Try to import HTML parsing libraries
try:
    from bs4 import BeautifulSoup
    import html5lib
    HTML_PARSING_AVAILABLE = True
except ImportError:
    HTML_PARSING_AVAILABLE = False
    BeautifulSoup = None

router = APIRouter(prefix="/api/v1", tags=["chat"])

# Cache for embedding model and paper indices
_embedding_model = None
_paper_indices = {}  # paper_id -> (faiss_index, chunks, metadata)
_paper_cache_dir = Path("paper_cache")

# Create cache directory
try:
    _paper_cache_dir.mkdir(exist_ok=True, parents=True)
except Exception:
    pass  # Directory might already exist


def get_embedding_model():
    """Get or create cached embedding model."""
    global _embedding_model
    if _embedding_model is None and EMBEDDINGS_AVAILABLE:
        _embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
    return _embedding_model


def _get_paper_id(paper: Dict[str, Any]) -> str:
    """Generate a unique ID for a paper."""
    # Use DOI, arxiv_id, or title+authors hash
    paper_id = paper.get("doi") or paper.get("arxiv_id") or ""
    if not paper_id:
        title = paper.get("title", "")
        authors = str(paper.get("authors", []))
        paper_id = hashlib.md5(f"{title}{authors}".encode()).hexdigest()[:16]
    return paper_id


def _extract_text_from_html(url: str) -> str:
    """Extract main article text from HTML webpage."""
    text = ""
    
    if not HTML_PARSING_AVAILABLE:
        return text
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(url, timeout=30, headers=headers)
        if response.status_code != 200:
            return text
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "header", "footer", "aside", "noscript"]):
            script.decompose()
        
        # Try to find main article content
        # Common article selectors
        article_selectors = [
            'article',
            'main article',
            '[role="article"]',
            '.article-content',
            '.paper-content',
            '.main-content',
            '#content',
            '.content',
            '.paper-body',
            '.abstract',
            '.article-body',
            '.entry-content',
            '.post-content'
        ]
        
        article_text = None
        for selector in article_selectors:
            article = soup.select_one(selector)
            if article:
                article_text = article
                break
        
        # If no article found, try to get body content
        if not article_text:
            article_text = soup.find('body')
        
        if article_text:
            # Get all text, preserving structure
            paragraphs = article_text.find_all(['p', 'div', 'section', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li'])
            for elem in paragraphs:
                elem_text = elem.get_text(separator=' ', strip=True)
                if elem_text and len(elem_text) > 20:  # Filter out very short text
                    # Preserve headings
                    if elem.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                        text += f"\n\n{elem_text}\n"
                    else:
                        text += elem_text + "\n\n"
            
            # If we didn't get much from structured elements, get all text
            if len(text) < 500:
                text = article_text.get_text(separator='\n\n', strip=True)
        
        # Clean up text (preserve paragraph structure)
        text = re.sub(r'\n{4,}', '\n\n', text)  # Remove excessive newlines but keep paragraphs
        text = re.sub(r'[ \t]+', ' ', text)  # Normalize spaces but keep newlines
        
    except Exception as e:
        pass
    
    return text


def _extract_text_from_pdf(pdf_url: str) -> str:
    """Extract text from PDF URL."""
    text = ""
    
    try:
        # Download PDF
        response = requests.get(pdf_url, timeout=30, stream=True)
        if response.status_code != 200:
            return text
        
        # Try PyMuPDF first (better quality)
        if PYMUPDF_AVAILABLE:
            try:
                import io
                pdf_bytes = io.BytesIO(response.content)
                doc = fitz.open(stream=pdf_bytes, filetype="pdf")
                for page in doc:
                    text += page.get_text()
                doc.close()
                return text
            except Exception:
                pass
        
        # Fallback to PyPDF2
        if PDF_EXTRACTION_AVAILABLE:
            try:
                import io
                pdf_bytes = io.BytesIO(response.content)
                pdf_reader = PyPDF2.PdfReader(pdf_bytes)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            except Exception:
                pass
    except Exception:
        pass
    
    return text


def _fetch_paper_full_text(paper: Dict[str, Any]) -> str:
    """Fetch full paper text from various sources - HTML first, then PDF."""
    link = paper.get("link", "")
    doi = paper.get("doi", "")
    source = paper.get("source", "").lower()
    arxiv_id = paper.get("arxiv_id", "")
    abstract = paper.get("abstract", "")
    
    full_text = abstract + "\n\n" if abstract else ""
    
    # Priority 1: Try to extract from HTML webpage (most reliable for content)
    if link and not link.endswith(".pdf") and "pdf" not in link.lower():
        html_text = _extract_text_from_html(link)
        if html_text and len(html_text) > 500:
            full_text = html_text + "\n\n" + full_text
            # If we got good HTML content, return early
            if len(html_text) > 2000:
                return full_text
    
    # Priority 2: Try to get ArXiv full text
    if source == "arxiv" or "arxiv" in link.lower():
        try:
            import arxiv
            
            if not arxiv_id:
                arxiv_match = re.search(r'arxiv\.org/(?:abs|pdf)/(\d+\.\d+)', link)
                if arxiv_match:
                    arxiv_id = arxiv_match.group(1)
            
            if arxiv_id:
                search = arxiv.Search(id_list=[arxiv_id])
                results = list(search.results())
                if results:
                    result = results[0]
                    # Get full abstract
                    if result.summary:
                        if result.summary not in full_text:
                            full_text = result.summary + "\n\n" + full_text
                    if result.title:
                        full_text = f"Title: {result.title}\n\n{full_text}"
                    
                    # Try to download PDF and extract text
                    if result.pdf_url:
                        pdf_text = _extract_text_from_pdf(result.pdf_url)
                        if pdf_text and len(pdf_text) > 500:
                            full_text += "\n\n" + pdf_text
                    
                    # Also try HTML version if available
                    if result.entry_id:
                        html_url = result.entry_id.replace('/abs/', '/html/')
                        if html_url != result.entry_id:
                            html_text = _extract_text_from_html(html_url)
                            if html_text and len(html_text) > 500:
                                full_text += "\n\n" + html_text
        except Exception:
            pass
    
    # Priority 3: Try to extract from PDF link if available
    if link and ("pdf" in link.lower() or link.endswith(".pdf")):
        pdf_text = _extract_text_from_pdf(link)
        if pdf_text and len(pdf_text) > 500:
            full_text += "\n\n" + pdf_text
    
    # Priority 4: Try Semantic Scholar for extended content
    if doi and len(full_text) < 2000:
        try:
            s2_url = f"https://api.semanticscholar.org/graph/v1/paper/{doi}?fields=abstract,title,authors,year,openAccessPdf,url"
            response = requests.get(s2_url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get("abstract") and data.get("abstract") not in full_text:
                    full_text += data.get("abstract", "") + "\n\n"
                
                # Try to get PDF from Semantic Scholar
                if data.get("openAccessPdf") and data.get("openAccessPdf").get("url"):
                    pdf_text = _extract_text_from_pdf(data["openAccessPdf"]["url"])
                    if pdf_text and len(pdf_text) > 500:
                        full_text += "\n\n" + pdf_text
                
                # Try HTML URL from Semantic Scholar
                if data.get("url") and data.get("url") not in full_text:
                    html_text = _extract_text_from_html(data["url"])
                    if html_text and len(html_text) > 500:
                        full_text += "\n\n" + html_text
        except Exception:
            pass
    
    return full_text if full_text.strip() else abstract


def _chunk_text(text: str, chunk_size: int = 512, overlap: int = 100) -> List[str]:
    """Split text into overlapping chunks."""
    if not text or len(text.strip()) < 50:
        return []
    
    # Split by sentences first
    sentences = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current_chunk = []
    current_length = 0
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
            
        sentence_length = len(sentence)
        
        if current_length + sentence_length > chunk_size and current_chunk:
            chunks.append(' '.join(current_chunk))
            # Keep last few sentences for overlap
            overlap_sentences = current_chunk[-2:] if len(current_chunk) >= 2 else current_chunk
            current_chunk = overlap_sentences
            current_length = sum(len(s) for s in current_chunk)
        
        current_chunk.append(sentence)
        current_length += sentence_length
    
    if current_chunk:
        chunks.append(' '.join(current_chunk))
    
    return chunks if chunks else [text[:chunk_size]]


def _index_paper(paper: Dict[str, Any]) -> tuple:
    """Index a paper: chunk, embed, and create FAISS index."""
    paper_id = _get_paper_id(paper)
    
    # Check cache
    cache_file = _paper_cache_dir / f"{paper_id}.pkl"
    if cache_file.exists():
        try:
            with open(cache_file, 'rb') as f:
                cached_data = pickle.load(f)
                return cached_data['index'], cached_data['chunks'], cached_data['metadata']
        except Exception:
            pass
    
    # Fetch full text
    full_text = _fetch_paper_full_text(paper)
    if not full_text or len(full_text.strip()) < 100:
        # Fallback to abstract
        full_text = paper.get("abstract", "")
    
    # Chunk the text
    chunks = _chunk_text(full_text, chunk_size=512, overlap=100)
    if not chunks:
        chunks = [full_text[:512]] if full_text else []
    
    # Create embeddings and FAISS index
    if EMBEDDINGS_AVAILABLE and chunks:
        model = get_embedding_model()
        if model:
            embeddings = model.encode(chunks, show_progress_bar=False)
            embeddings = np.array(embeddings).astype('float32')
            
            # Create FAISS index
            dimension = embeddings.shape[1]
            index = faiss.IndexFlatL2(dimension)
            index.add(embeddings)
            
            metadata = {
                'paper_id': paper_id,
                'title': paper.get("title", ""),
                'num_chunks': len(chunks),
                'text_length': len(full_text)
            }
            
            # Cache the index
            try:
                with open(cache_file, 'wb') as f:
                    pickle.dump({
                        'index': index,
                        'chunks': chunks,
                        'metadata': metadata
                    }, f)
            except Exception:
                pass
            
            return index, chunks, metadata
    
    # Fallback: return chunks without indexing
    return None, chunks, {'paper_id': paper_id, 'num_chunks': len(chunks)}


def _retrieve_relevant_chunks(question: str, index, chunks: List[str], top_k: int = 10) -> List[str]:
    """Retrieve top-k relevant chunks using FAISS."""
    if not EMBEDDINGS_AVAILABLE or not chunks or index is None:
        # Fallback: return first chunks
        return chunks[:top_k]
    
    try:
        model = get_embedding_model()
        if not model:
            return chunks[:top_k]
        
        # Embed the question
        question_embedding = model.encode([question], show_progress_bar=False)
        question_embedding = np.array(question_embedding).astype('float32')
        
        # Search FAISS index - get more chunks for better coverage
        k = min(top_k * 2, len(chunks))  # Get 2x chunks initially
        distances, indices = index.search(question_embedding, k)
        
        # Get relevant chunks with distance threshold
        relevant_chunks = []
        max_distance = 1.5  # L2 distance threshold (lower = more relevant)
        
        for i, idx in enumerate(indices[0]):
            if 0 <= idx < len(chunks):
                distance = distances[0][i]
                if distance <= max_distance or len(relevant_chunks) < top_k:
                    relevant_chunks.append(chunks[idx])
                    if len(relevant_chunks) >= top_k:
                        break
        
        return relevant_chunks if relevant_chunks else chunks[:top_k]
    except Exception:
        return chunks[:top_k]


def _call_llm(prompt: str, groq_key: str, model: str = "llama-3.3-70b-versatile", temperature: float = 0.1) -> str:
    """Call Groq LLM API with strict no-hallucination settings."""
    headers = {
        "Authorization": f"Bearer {groq_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a precise research assistant. You MUST only use information that is explicitly stated in the provided text. NEVER infer, assume, or make up information. If information is not in the text, say so clearly."},
            {"role": "user", "content": prompt}
        ],
        "temperature": temperature,  # Lower temperature for more deterministic, less creative answers
        "max_tokens": 2000,
        "stream": False
    }
    
    try:
        res = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30
        )
        if res.status_code != 200:
            raise Exception(f"Groq API Error: {res.status_code} - {res.text}")
        return res.json()["choices"][0]["message"]["content"]
    except Exception as e:
        raise Exception(f"LLM API call failed: {e}")


def _format_paper_context(paper: Dict[str, Any], relevant_chunks: List[str]) -> str:
    """Format paper information with RAG chunks for LLM."""
    title = paper.get("title", "N/A")
    abstract = paper.get("abstract", "No abstract available")
    authors = paper.get("authors", [])
    
    # Handle authors
    authors_list = []
    if authors:
        for author in authors:
            if isinstance(author, str):
                authors_list.append(author)
            elif isinstance(author, dict):
                authors_list.append(author.get("name", "") or author.get("author", ""))
            elif hasattr(author, "name"):
                authors_list.append(getattr(author, "name", ""))
            else:
                authors_list.append(str(author))
    
    authors_str = ", ".join([a for a in authors_list if a]) if authors_list else "Unknown authors"
    year = paper.get("year", "Unknown year")
    venue = paper.get("venue", paper.get("source", "Unknown venue"))
    
    context = f"""Paper Information:
Title: {title}
Authors: {authors_str}
Year: {year}
Venue/Source: {venue}
Abstract: {abstract}

=== FULL PAPER CONTENT SECTIONS ===
The following sections contain the actual text from the paper. Use ONLY information that is explicitly stated in these sections."""

    for i, chunk in enumerate(relevant_chunks, 1):
        context += f"\n\n--- Section {i} ---\n{chunk}"
    
    context += "\n\n=== END OF PAPER CONTENT ==="
    
    return context


@router.post(
    "/chat/paper",
    response_model=PaperChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Chat with a Paper using RAG",
    description="Ask questions about a specific paper. Uses RAG to retrieve relevant sections from the full paper text.",
    responses={
        200: {"description": "Answer generated successfully"},
        400: {"model": ErrorResponse, "description": "Invalid request"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def chat_with_paper(
    request: PaperChatRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator_from_env)
) -> PaperChatResponse:
    """
    Chat with a specific paper using RAG.
    
    - **paper**: Paper object containing title, abstract, authors, link, etc.
    - **question**: User's question about the paper
    
    Returns an answer based on retrieved relevant sections from the full paper.
    """
    try:
        # Get Groq API key
        groq_key = orchestrator.groq_key
        if not groq_key:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Groq API key not configured"
            )
        
        # Step 1: Index the paper (chunk, embed, create FAISS index)
        index, chunks, metadata = _index_paper(request.paper)
        
        # Step 2: Retrieve relevant chunks using RAG
        relevant_chunks = _retrieve_relevant_chunks(request.question, index, chunks, top_k=12)
        
        # Step 3: Format context with retrieved chunks
        paper_context = _format_paper_context(request.paper, relevant_chunks)
        
        # Step 4: Create prompt with strict instructions
        prompt = f"""{paper_context}

User Question: {request.question}

STRICT ANSWERING RULES - FOLLOW EXACTLY:
1. Read each section carefully and identify if it contains information relevant to the question
2. If the information is present: Quote the EXACT text from the section(s) that answers the question
3. If the information is NOT present: State clearly "This information is not mentioned in the provided sections"
4. DO NOT:
   - Make inferences or assumptions
   - Combine information from different sections to create new information
   - Describe what sections "might" contain or "explore" - only state what they explicitly say
   - Reference section numbers that don't exist or information that isn't there
5. For lists (like "applications mentioned"): Only list items that are EXPLICITLY stated in the sections
6. Format: Start with "Based on the provided sections:" then quote or paraphrase the exact relevant text
7. If multiple sections contain relevant info, cite each: "[Section X] states: [exact quote]"

Answer:"""
        
        # Step 5: Call LLM with low temperature for deterministic answers
        answer = _call_llm(prompt, groq_key, temperature=0.1)
        
        return PaperChatResponse(
            answer=answer,
            paper_title=request.paper.get("title", "Unknown"),
            question=request.question
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating answer: {str(e)}"
        )
