import os
import requests
import json
import arxiv
from typing import List, Dict, Any, Optional
from agents.base_agent import BaseAgent
import time
import random

# SerpAPI import
try:
    from serpapi import GoogleSearch
except ImportError:
    GoogleSearch = None

# Scholarly import for slow Google Scholar queries
try:
    from scholarly import scholarly
except ImportError:
    scholarly = None


class GenerationAgent(BaseAgent):
    """Active Researcher Agent - Fetches real papers and synthesizes structured mini-papers."""

    def __init__(self, serpapi_key: str = None, groq_key: str = None, config: Dict[str, Any] = None):
        super().__init__(config)
        self.serpapi_key = serpapi_key
        self.groq_key = groq_key
        self.model = config.get("model", "llama-3.3-70b-versatile") if config else "llama-3.3-70b-versatile"
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.temperature = config.get("temperature", 0.6) if config else 0.6
        self.synthesis_limit = config.get("synthesis_papers_limit", 10) if config else 10
        self.parallel_fetch = config.get("parallel_fetch", False) if config else False

        # Learning parameters
        self.successful_query_patterns = []

        self.role = (
            "You are the Generation Agent in NeuroGen AI Research System. "
            "Your task is to synthesize structured research papers from REAL academic sources. "
            "CRITICAL: Only use information from the provided source papers. "
            "DO NOT fabricate titles, authors, DOIs, or links. "
            "All references must be valid and verifiable."
        )

    # -------------------
    # Query optimization for API limits
    # -------------------
    def _optimize_query_for_search(self, query: str, max_length: int = 200) -> str:
        """
        Optimize query for search APIs that have URL length limits.
        Uses LLM to generate focused search query, or extracts key domain-specific terms.
        """
        # Remove extra whitespace
        query = ' '.join(query.split())
        
        # If query is short enough, return as-is
        if len(query) <= max_length:
            return query
        
        # Try to use LLM to generate a focused search query (if available)
        if self.groq_key:
            try:
                llm_query = self._generate_search_query_with_llm(query, max_length)
                if llm_query and len(llm_query) <= max_length:
                    return llm_query
            except Exception as e:
                # If LLM fails, fall back to keyword extraction
                pass
        
        # Fallback: Extract key domain-specific terms
        return self._extract_key_terms(query, max_length)
    
    def _generate_search_query_with_llm(self, long_query: str, max_length: int = 200) -> str:
        """Use LLM to generate a concise, focused search query from a long description."""
        prompt = f"""Given this research description, generate a concise academic search query (max {max_length} characters) that captures the core research topic and key terms for finding relevant papers.

Description: {long_query}

Generate a focused search query with the most important keywords and concepts. Focus on:
- Main research domain/topic
- Key technical terms
- Specific systems, methods, or applications mentioned
- Important concepts

Return ONLY the search query, nothing else. Keep it under {max_length} characters."""
        
        try:
            response = self._call_llm(prompt, temperature=0.3)
            # Clean up response
            query = response.strip()
            # Remove quotes if present
            if query.startswith('"') and query.endswith('"'):
                query = query[1:-1]
            if query.startswith("'") and query.endswith("'"):
                query = query[1:-1]
            # Remove any prefix like "Search query:" or "Query:"
            for prefix in ["Search query:", "Query:", "Search:", "Academic search query:"]:
                if query.lower().startswith(prefix.lower()):
                    query = query[len(prefix):].strip()
            return query[:max_length]
        except Exception:
            return None
    
    def _extract_key_terms(self, query: str, max_length: int = 200) -> str:
        """Extract key domain-specific terms from query."""
        # Remove extra whitespace
        query = ' '.join(query.split())
        
        # Domain-specific keywords that should be prioritized
        domain_keywords = {
            'healthcare', 'health', 'medical', 'medicine', 'clinical', 'patient', 'drug', 'medication',
            'digital', 'technology', 'system', 'platform', 'application', 'software',
            'information', 'data', 'management', 'access', 'accurate', 'comprehensive',
            'artificial intelligence', 'machine learning', 'ai', 'ml', 'deep learning',
            'computer vision', 'nlp', 'natural language', 'robotics',
            'physics', 'quantum', 'particle', 'gravitational', 'wave',
            'biology', 'genetics', 'neuroscience', 'chemistry'
        }
        
        # Split into sentences and extract key phrases
        sentences = query.split('.')
        key_phrases = []
        
        # Look for domain-specific terms and important phrases
        query_lower = query.lower()
        found_domains = []
        for domain_term in domain_keywords:
            if domain_term in query_lower:
                found_domains.append(domain_term)
        
        # Extract important multi-word phrases (2-4 words)
        words = query.split()
        important_phrases = []
        
        # Look for capitalized terms (likely important: names, systems, etc.)
        capitalized_terms = [w for w in words if w and w[0].isupper() and len(w) > 2]
        
        # Extract 2-3 word phrases that contain domain terms
        for i in range(len(words) - 1):
            phrase_2 = ' '.join(words[i:i+2]).lower()
            if any(term in phrase_2 for term in found_domains[:5]):  # Use top 5 domain matches
                important_phrases.append(' '.join(words[i:i+2]))
            if i < len(words) - 2:
                phrase_3 = ' '.join(words[i:i+3]).lower()
                if any(term in phrase_3 for term in found_domains[:3]):  # Use top 3 domain matches
                    important_phrases.append(' '.join(words[i:i+3]))
        
        # Combine: domain terms + important phrases + capitalized terms
        result_parts = []
        current_length = 0
        
        # Add important capitalized terms (like "MEdTalk")
        for term in capitalized_terms[:3]:
            if current_length + len(term) + 1 <= max_length:
                result_parts.append(term)
                current_length += len(term) + 1
        
        # Add domain-specific keywords
        for domain in found_domains[:8]:  # Top 8 domain terms
            if domain not in ' '.join(result_parts).lower():
                if current_length + len(domain) + 1 <= max_length:
                    result_parts.append(domain)
                    current_length += len(domain) + 1
        
        # Add important phrases
        for phrase in important_phrases[:5]:  # Top 5 phrases
            if phrase.lower() not in ' '.join(result_parts).lower():
                if current_length + len(phrase) + 1 <= max_length:
                    result_parts.append(phrase)
                    current_length += len(phrase) + 1
        
        if result_parts:
            return ' '.join(result_parts)[:max_length]
        
        # Fallback: extract important words (longer words, not stop words)
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'should', 'could', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'it', 'its', 'they', 'them', 'their'}
        important_words = [w.strip('.,!?;:') for w in words if len(w.strip('.,!?;:')) > 4 and w.lower() not in stop_words]
        
        if important_words:
            optimized = []
            current_length = 0
            for word in important_words[:12]:  # Top 12 important words
                word_clean = word.strip('.,!?;:')
                if current_length + len(word_clean) + 1 <= max_length:
                    optimized.append(word_clean)
                    current_length += len(word_clean) + 1
                else:
                    break
            if optimized:
                return ' '.join(optimized)
        
        # Final fallback: truncate at word boundary
        return query[:max_length].rsplit(' ', 1)[0]
    
    # -------------------
    # ArXiv
    # -------------------
    def _fetch_arxiv(self, query: str, max_results: int = 15) -> List[Dict[str, Any]]:
        papers = []
        try:
            # Optimize query to avoid URL length issues
            optimized_query = self._optimize_query_for_search(query, max_length=200)
            safe_max = min(max_results, 50)
            search = arxiv.Search(query=optimized_query, max_results=safe_max, sort_by=arxiv.SortCriterion.Relevance)
            for i, result in enumerate(search.results()):
                if i >= safe_max:
                    break
                paper_data = {
                    "title": result.title,
                    "abstract": result.summary[:500],
                    "authors": [author.name for author in result.authors[:5]],
                    "year": result.published.year if result.published else None,
                    "venue": "arXiv",
                    "doi": getattr(result, 'doi', "") or "",
                    "link": result.pdf_url or result.entry_id,
                    "source": "arXiv",
                    "arxiv_id": result.entry_id.split('/')[-1] if '/' in result.entry_id else ""
                }
                papers.append(paper_data)
        except Exception as e:
            print(f"⚠️ ArXiv error: {e}")
        return papers

    # -------------------
    # Google Scholar (SerpAPI + Scholarly fallback)
    # -------------------
    def _fetch_google_scholar(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        papers = []
        # Optimize query to avoid URL length issues
        optimized_query = self._optimize_query_for_search(query, max_length=200)

        # Try SerpAPI first if available
        if self.serpapi_key and GoogleSearch:
            try:
                search = GoogleSearch({
                    "q": optimized_query,
                    "api_key": self.serpapi_key,
                    "engine": "google_scholar",
                    "num": max_results
                })
                results = search.get_dict()
                for item in results.get("organic_results", []):
                    authors_raw = item.get("publication_info", {}).get("authors", []) if isinstance(item.get("publication_info"), dict) else []
                    authors_list = [a if isinstance(a, str) else a.get("name", "") for a in authors_raw]
                    paper_data = {
                        "title": item.get("title", ""),
                        "abstract": item.get("snippet", ""),
                        "authors": [a for a in authors_list if a],
                        "year": None,
                        "venue": item.get("publication_info", {}).get("summary", "") if isinstance(item.get("publication_info"), dict) else "",
                        "doi": "",
                        "link": item.get("link", ""),
                        "source": "Google Scholar"
                    }
                    if paper_data["title"]:
                        papers.append(paper_data)
            except Exception as e:
                print(f"⚠️ Google Scholar (SerpAPI) error: {e}")

        # Scholarly fallback for slow queries
        if scholarly and (not papers or len(papers) < max_results):
            try:
                search_results = scholarly.search_pubs(optimized_query)
                for i, pub in enumerate(search_results):
                    if i + len(papers) >= max_results:
                        break
                    try:
                        pub.fill()
                    except:
                        continue
                    authors = getattr(pub, 'bib', {}).get('author', [])
                    authors_list = []
                    if authors:
                        if isinstance(authors, list):
                            for a in authors:
                                if isinstance(a, str):
                                    authors_list.append(a)
                                elif isinstance(a, dict):
                                    authors_list.append(a.get('name', ''))
                    paper_data = {
                        "title": getattr(pub, 'bib', {}).get('title', ''),
                        "abstract": getattr(pub, 'bib', {}).get('abstract', ''),
                        "authors": authors_list,
                        "year": getattr(pub, 'bib', {}).get('year', None),
                        "venue": getattr(pub, 'bib', {}).get('journal', ''),
                        "doi": getattr(pub, 'bib', {}).get('doi', ''),
                        "link": getattr(pub, 'eprint_url', ''),
                        "source": "Google Scholar"
                    }
                    if paper_data["title"]:
                        papers.append(paper_data)
                        time.sleep(1.0 + random.random() * 0.5)
            except Exception as e:
                print(f"⚠️ Google Scholar (scholarly) error: {e}")
                time.sleep(1.0 + random.random() * 0.5)

        return papers

    # -------------------
    # LLM call
    # -------------------
    def _call_llm(self, prompt: str, temperature: Optional[float] = None) -> str:
        headers = {
            "Authorization": f"Bearer {self.groq_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.role},
                {"role": "user", "content": prompt}
            ],
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": 1200,
            "stream": False,
            "response_format": {"type": "json_object"} if "JSON" in prompt.upper() else None
        }
        if payload["response_format"] is None:
            del payload["response_format"]
        try:
            res = requests.post(self.groq_url, headers=headers, json=payload, timeout=20)
            if res.status_code != 200:
                raise Exception(f"Groq API Error: {res.status_code} - {res.text}")
            return res.json()["choices"][0]["message"]["content"]
        except Exception as e:
            raise Exception(f"LLM API call failed: {e}")

    # -------------------
    # Paper synthesis
    # -------------------
    def _synthesize_paper(self, query: str, papers: List[Dict[str, Any]], context: Optional[str] = None) -> Dict[str, Any]:
        papers_context = []
        for i, paper in enumerate(papers[:self.synthesis_limit], 1):
            title = paper.get('title', 'N/A')[:80]
            authors_raw = paper.get('authors', [])[:2]
            authors_clean = []
            for author in authors_raw:
                if isinstance(author, str):
                    authors_clean.append(author)
                elif isinstance(author, dict):
                    authors_clean.append(author.get('name', '') or author.get('author', ''))
                elif hasattr(author, 'name'):
                    authors_clean.append(getattr(author, 'name', ''))
                else:
                    authors_clean.append(str(author))
            authors = ', '.join([a for a in authors_clean if a]) or 'N/A'
            abstract = paper.get('abstract', '')[:150]
            year = paper.get('year', 'N/A')
            paper_str = f"{i}. {title} ({authors}, {year})\n{abstract}\n"
            papers_context.append(paper_str)

        context_section = f"\nUser Context from Previous Queries:\n{context}\n" if context else ""

        prompt = f"""Research Query: {query}

{context_section}

Retrieved Academic Papers (REAL sources only):
{''.join(papers_context)}

Generate JSON:
{{
  "title": "Concise title",
  "abstract": "2-3 sentence summary",
  "introduction": "Brief intro",
  "key_findings": "Key findings",
  "applications": "Applications",
  "references": [{{"title": "...", "authors": [...], "year": YYYY, "venue": "...", "doi": "...", "link": "..."}}]
}}

Use ONLY provided papers. Return valid JSON."""
        response = self._call_llm(prompt, temperature=0.5)
        if "```json" in response:
            response = response.split("```json")[1].split("```")[0].strip()
        elif "```" in response:
            response = response.split("```")[1].split("```")[0].strip()

        try:
            paper_json = json.loads(response)
        except json.JSONDecodeError:
            paper_json = {
                "title": f"Research on {query}",
                "abstract": papers[0].get("abstract", "")[:200] if papers else "No abstract available",
                "introduction": f"This research examines {query} based on analysis of {len(papers)} academic papers.",
                "key_findings": "See referenced papers for detailed findings.",
                "applications": "Various applications in the field.",
                "references": papers[:5]
            }
        return paper_json

    # -------------------
    # Main process
    # -------------------
    def process(self, query: str, proximity_context: Optional[str] = None) -> Dict[str, Any]:
        config = self.config or {}
        sources_config = config.get("sources", {})
        all_papers = []

        # Sequential fetch with delay
        if sources_config.get("arxiv", {}).get("enabled", True):
            all_papers.extend(self._fetch_arxiv(query, sources_config.get("arxiv", {}).get("max_results", 5)))
            time.sleep(1 + random.random() * 0.5)

        if sources_config.get("google_scholar", {}).get("enabled", True):
            all_papers.extend(self._fetch_google_scholar(query, sources_config.get("google_scholar", {}).get("max_results", 5)))
            time.sleep(1 + random.random() * 0.5)

        if not all_papers:
            raise Exception("No papers retrieved from any source. Check API keys and network connectivity.")

        # Remove duplicates by title
        unique_papers = []
        seen_titles = set()
        for paper in all_papers:
            title_lower = paper.get("title", "").lower()
            if title_lower and title_lower not in seen_titles:
                seen_titles.add(title_lower)
                unique_papers.append(paper)

        if unique_papers:
            self.successful_query_patterns.append({
                "query": query,
                "paper_count": len(unique_papers),
                "sources": [p.get("source") for p in unique_papers]
            })

        synthesized_paper = self._synthesize_paper(query, unique_papers, proximity_context)

        return {
            "agent": "GenerationAgent",
            "query": query,
            "retrieved_papers": unique_papers,
            "paper_count": len(unique_papers),
            "synthesized_paper": synthesized_paper,
            "sources": {
                "arxiv": len([p for p in unique_papers if p.get("source") == "arXiv"]),
                "google_scholar": len([p for p in unique_papers if p.get("source") == "Google Scholar"])
            }
        }
