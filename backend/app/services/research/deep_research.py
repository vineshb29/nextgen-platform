"""
Enhanced Deep Research Service
Multi-level iterative research with LLM-based analysis.
Inspired by DeepResearchAgent architecture.
"""

import logging
import asyncio
from typing import List, Dict, Any, Optional
from app.core.llm_client import chat
from app.services.research.web_search import web_search

logger = logging.getLogger(__name__)


async def generate_clarifying_questions(query: str) -> Dict[str, Any]:
    """
    Generate 2-3 clarifying questions to refine the research scope.
    
    Args:
        query: Initial user query
        
    Returns:
        Dictionary with 'questions' list and 'needs_clarification' boolean
    """
    try:
        system = """You are a research assistant. Analyze the user's query and determine if it would benefit from clarification.
If the query is too broad, vague, or could have multiple interpretations, generate 2-3 specific clarifying questions.
If the query is already specific and clear, respond with "NO_CLARIFICATION_NEEDED".

Questions should help narrow down:
- Time frame (recent vs historical)
- Geographic scope (specific country/region)
- Specific aspect of a broad topic
- Target audience or use case"""
        
        user = f"""Query: {query}

Should we ask clarifying questions? If yes, provide 2-3 questions. If no, respond with "NO_CLARIFICATION_NEEDED"."""
        
        response = chat(
            system=system,
            user=user,
            temperature=0.4
        )
        
        response_text = response.strip()
        
        # Check if clarification is needed
        if "NO_CLARIFICATION_NEEDED" in response_text.upper():
            return {
                "needs_clarification": False,
                "questions": []
            }
        
        # Parse questions from response
        questions = []
        for line in response_text.split("\n"):
            line = line.strip()
            if line and len(line) > 10:  # Skip empty or very short lines
                # Remove numbering like "1.", "2)", "-", etc.
                cleaned = line.lstrip("1234567890.-) ").strip()
                if cleaned and not cleaned.startswith("#"):
                    questions.append(cleaned)
        
        return {
            "needs_clarification": len(questions) > 0,
            "questions": questions[:3]  # Max 3 questions
        }
        
    except Exception as e:
        logger.error(f"Failed to generate clarifying questions: {e}")
        return {
            "needs_clarification": False,
            "questions": []
        }


async def deep_research(
    query: str, 
    max_iterations: int = 4,
    results_per_search: int = 8,
    fetch_content: bool = True
) -> Dict[str, Any]:
    """
    Perform comprehensive deep research with multi-level search and LLM-based analysis.
    
    Advanced features:
    1. Initial web search with full content fetching
    2. LLM-based insight extraction with relevance scoring
    3. Intelligent follow-up query generation
    4. Iterative deepening (up to max_iterations)
    5. Comprehensive synthesis with detailed analysis
    
    Args:
        query: Research query/question
        max_iterations: Number of research iterations (default: 4, increased for depth)
        results_per_search: Results per search query (default: 8, increased for breadth)
        fetch_content: Whether to fetch full page content (default: True)
        
    Returns:
        Dictionary with 'query', 'insights', 'sources', and comprehensive 'summary'
    """
    try:
        all_insights = []
        all_sources = []
        queries_explored = [query]
        
        # Step 1: Optimize the query for better search results
        logger.info(f"🔍 Starting deep research for: {query}")
        optimized_query = await _optimize_query(query)
        logger.info(f"🎯 Optimized query: {optimized_query}")
        
        # Step 2: Initial search with content fetching
        initial_results = await web_search(
            optimized_query, 
            num_results=results_per_search,
            fetch_content=fetch_content
        )
        
        if not initial_results.get("success"):
            return {
                "query": query,
                "insights": [],
                "sources": [],
                "summary": "Deep research failed: Unable to perform initial web search.",
                "success": False
            }
        
        all_sources.extend(initial_results.get("results", []))
        
        # Step 3: Extract insights from initial results
        initial_insights = await _extract_insights_from_results(
            query, 
            initial_results.get("results", [])
        )
        all_insights.extend(initial_insights)
        logger.info(f"📊 Extracted {len(initial_insights)} insights from initial search")
        
        # Step 4: Iterative deepening research
        for iteration in range(max_iterations - 1):
            logger.info(f"🔄 Deep research iteration {iteration + 2}/{max_iterations}")
            
            # Generate follow-up queries based on current insights
            follow_up_queries = await _generate_follow_up_queries(
                query,
                queries_explored,
                all_insights
            )
            
            if not follow_up_queries:
                logger.info("✓ No more follow-up queries needed, research complete")
                break
            
            # Search and analyze follow-up queries (increased to 3 per iteration for depth)
            for follow_up in follow_up_queries[:3]:
                queries_explored.append(follow_up)
                logger.info(f"🔎 Following up: {follow_up}")
                
                follow_up_results = await web_search(
                    follow_up, 
                    num_results=results_per_search,
                    fetch_content=fetch_content
                )
                
                if follow_up_results.get("success"):
                    all_sources.extend(follow_up_results.get("results", []))
                    
                    follow_up_insights = await _extract_insights_from_results(
                        follow_up,
                        follow_up_results.get("results", [])
                    )
                    all_insights.extend(follow_up_insights)
                    logger.info(f"📊 Extracted {len(follow_up_insights)} additional insights")
        
        # Step 5: Generate comprehensive research report using LLM
        final_summary = await _generate_comprehensive_report(
            query, 
            all_insights, 
            all_sources,
            queries_explored
        )
        
        logger.info(f"✅ Deep research complete: {len(all_insights)} insights from {len(all_sources)} sources")
        
        return {
            "query": query,
            "optimized_query": optimized_query,  # Include optimized query for display
            "insights": all_insights,
            "results": all_sources,  # Use 'results' for consistency with web_search
            "sources": all_sources,  # Keep for backward compatibility
            "summary": final_summary,
            "queries_explored": queries_explored,
            "success": True
        }
        
    except Exception as e:
        logger.error(f"Deep research failed for query '{query}': {e}")
        return {
            "query": query,
            "optimized_query": query,
            "insights": [],
            "results": [],
            "sources": [],
            "summary": f"Deep research failed: {str(e)}",
            "success": False
        }


async def _optimize_query(query: str) -> str:
    """
    Optimize the search query using LLM for better search results.
    
    Args:
        query: Original user query
        
    Returns:
        Optimized search query
    """
    try:
        system = "You are a research assistant. Optimize queries for web search. Make them more specific, use relevant keywords, and ensure they're clear and concise. Return ONLY the optimized query without any explanation."
        
        user = f"""Original query: {query}

Optimized query:"""
        
        response = chat(
            system=system,
            user=user,
            temperature=0.3
        )
        
        optimized = response.strip()
        
        # If optimization failed or is too similar, use original
        if not optimized or len(optimized) < 3 or optimized.lower() == query.lower():
            return query
        
        return optimized
        
    except Exception as e:
        logger.warning(f"Query optimization failed: {e}, using original query")
        return query


async def _extract_insights_from_results(
    query: str, 
    results: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Extract detailed insights from search results using LLM with relevance scoring."""
    if not results:
        return []
    
    try:
        # Prepare content for analysis - use MUCH more content for detailed analysis
        content_parts = []
        for result in results:
            content = result.get('content', '') or result.get('snippet', '')
            # Increased from 500 to 3000 characters for much more detail
            content_parts.append(
                f"Title: {result.get('title', 'Untitled')}\n"
                f"Source: {result.get('url', '')}\n"
                f"Content: {content[:3000]}...\n"
            )
        
        combined_content = "\n---\n".join(content_parts)
        
        # Enhanced prompt for extracting MORE and MORE DETAILED insights
        system = """You are an expert research analyst. Extract comprehensive, detailed insights from web search results. 
Focus on:
- Specific facts, statistics, dates, and figures
- Key concepts and their explanations
- Important relationships and implications
- Context and background information
- Practical applications and examples

Provide detailed insights, not just brief summaries."""
        
        user = f"""Analyze the following web search results and extract 5-8 detailed insights related to: "{query}"

Web Search Results:
{combined_content}

For each insight:
1. Extract a detailed, comprehensive insight (2-4 sentences with specific details)
2. Include relevant facts, figures, dates, or examples where available
3. Assign a relevance score from 0.0 to 1.0 (how relevant to the query)

Format your response exactly as:
Insight 1: [your detailed insight text with specifics]
Relevance: [0.0-1.0]

Insight 2: [your detailed insight text with specifics]
Relevance: [0.0-1.0]

Extract 5-8 insights with comprehensive details and factual information."""
        
        response = chat(
            system=system,
            user=user,
            temperature=0.3
        )
        
        # Parse insights from response
        insights = _parse_insights_from_response(response, results)
        return insights
        
    except Exception as e:
        logger.error(f"Failed to extract insights: {e}")
        return []


def _parse_insights_from_response(
    response: str, 
    sources: List[Dict[str, str]]
) -> List[Dict[str, Any]]:
    """Parse insights from LLM response."""
    insights = []
    
    try:
        lines = response.split("\n")
        current_insight = None
        
        for line in lines:
            line = line.strip()
            
            if line.lower().startswith("insight"):
                # Extract insight text
                if ":" in line:
                    insight_text = line.split(":", 1)[1].strip()
                    current_insight = {
                        "content": insight_text,
                        "relevance": 0.7,  # Default
                        "sources": [s.get("url") for s in sources[:1]]
                    }
            elif line.lower().startswith("relevance") and current_insight:
                # Extract relevance score
                if ":" in line:
                    try:
                        score_str = line.split(":", 1)[1].strip()
                        score = float(score_str)
                        current_insight["relevance"] = min(max(score, 0.0), 1.0)
                    except:
                        pass
                
                insights.append(current_insight)
                current_insight = None
        
        # Add last insight if not added
        if current_insight:
            insights.append(current_insight)
        
    except Exception as e:
        logger.error(f"Failed to parse insights: {e}")
    
    return insights


async def _generate_follow_up_queries(
    original_query: str,
    queries_explored: List[str],
    insights: List[Dict[str, Any]]
) -> List[str]:
    """Generate intelligent follow-up research queries based on current insights."""
    if not insights:
        return []
    
    try:
        # Summarize top insights (increased from 5 to 10 for better context)
        insights_summary = "\n".join([
            f"- {insight['content']} (relevance: {insight.get('relevance', 0.7):.1f})"
            for insight in sorted(insights, key=lambda x: x.get('relevance', 0.7), reverse=True)[:10]
        ])
        
        system = """You are a research assistant. Generate specific follow-up search queries to explore knowledge gaps and deepen understanding.
Focus on:
- Unexplored aspects of the topic
- Deeper dives into key findings
- Related areas that would provide context
- Practical applications or examples
Return ONLY the queries without numbering or explanation."""
        
        user = f"""Based on the research findings so far, generate 3 specific follow-up search queries to explore gaps or deepen understanding.

Original query: {original_query}
Queries already explored: {', '.join(queries_explored)}

Key insights discovered:
{insights_summary}

Generate 3 concise, specific follow-up queries that would help:
1. Address gaps in our knowledge
2. Explore related important aspects in depth
3. Find practical examples or applications

Follow-up queries:"""
        
        response = chat(
            system=system,
            user=user,
            temperature=0.5
        )
        
        # Parse queries from response
        queries = [
            line.strip().lstrip("1234567890.-) ")
            for line in response.split("\n")
            if line.strip() and not line.strip().startswith("#")
        ]
        
        return queries[:3]  # Increased from 2 to 3
        
    except Exception as e:
        logger.error(f"Failed to generate follow-up queries: {e}")
        return []


async def _generate_comprehensive_report(
    query: str,
    insights: List[Dict[str, Any]],
    sources: List[Dict[str, str]],
    queries_explored: List[str]
) -> str:
    """Generate a comprehensive, detailed research report using LLM."""
    if not insights:
        return "No significant insights found during research."
    
    try:
        # Sort insights by relevance
        sorted_insights = sorted(insights, key=lambda x: x.get("relevance", 0), reverse=True)
        
        # Prepare detailed insights for LLM
        insights_text = "\n\n".join([
            f"Insight {i+1} (Relevance: {insight.get('relevance', 0):.2f}):\n{insight.get('content', '')}"
            for i, insight in enumerate(sorted_insights)
        ])
        
        # Prepare source information
        unique_sources = {s.get("url"): s for s in sources}.values()
        sources_text = "\n".join([
            f"- {source.get('title', 'Untitled')}\n  URL: {source.get('url', '')}"
            for source in list(unique_sources)[:15]
        ])
        
        system = """You are an expert research analyst and technical writer. Generate comprehensive, detailed research reports.

Your report should:
1. Start with an executive summary (2-3 paragraphs)
2. Provide detailed analysis organized into clear sections
3. Include specific facts, figures, dates, and examples
4. Explain key concepts thoroughly
5. Discuss implications and practical applications
6. Use markdown formatting (headers, bold, lists, etc.)
7. Be extensive and detailed - aim for depth over brevity
8. Synthesize information, don't just list findings

Format using markdown with clear section headers (##)."""
        
        user = f"""Generate a comprehensive research report based on the following deep research findings.

**Research Query:** {query}

**Research Process:**
- Explored {len(queries_explored)} search queries: {', '.join(queries_explored[:5])}{'...' if len(queries_explored) > 5 else ''}
- Analyzed {len(sources)} sources
- Extracted {len(insights)} insights

**Key Insights Discovered:**
{insights_text}

**Sources Consulted:**
{sources_text}

Generate a detailed, comprehensive research report that:
1. Synthesizes all findings into a coherent narrative
2. Provides extensive detail on key topics
3. Includes specific facts, figures, and examples from the research
4. Organizes information into clear, logical sections
5. Discusses implications and practical applications
6. Uses markdown formatting for readability

Make this report extensive and detailed - this is a deep research report that should provide comprehensive coverage of the topic."""
        
        response = chat(
            system=system,
            user=user,
            temperature=0.4,
            max_tokens=100000  # Allow for longer, more detailed responses
        )
        
        return response.strip()
        
    except Exception as e:
        logger.error(f"Failed to generate comprehensive report: {e}")
        # Fallback to simple summary
        return _synthesize_simple_summary(query, insights, sources)


def _synthesize_simple_summary(
    query: str,
    insights: List[Dict[str, Any]],
    sources: List[Dict[str, str]]
) -> str:
    """Fallback: Generate simple summary if LLM report generation fails."""
    sorted_insights = sorted(insights, key=lambda x: x.get("relevance", 0), reverse=True)
    
    summary_parts = [
        f"# Deep Research Report: {query}\n\n",
        f"**Research Overview:** Analyzed {len(sources)} sources and extracted {len(insights)} insights.\n\n",
        "## Key Findings\n\n"
    ]
    
    for i, insight in enumerate(sorted_insights[:15], 1):
        content = insight.get("content", "")
        relevance = insight.get("relevance", 0)
        summary_parts.append(f"{i}. {content} *(relevance: {relevance:.2f})*\n\n")
    
    if sources:
        summary_parts.append("\n## Sources Consulted\n\n")
        unique_sources = {s.get("url"): s for s in sources}.values()
        for i, source in enumerate(list(unique_sources)[:15], 1):
            summary_parts.append(f"{i}. [{source.get('title', 'Untitled')}]({source.get('url', '')})\n")
    
    return "".join(summary_parts)
