import pytest
from app.services.pipeline import run_pipeline

# Dummy chat history for testing
chat_history = []

# Dummy files context
files_context = ""

def test_pipeline_merges_index_and_local_kb():
    # Use a real client name from the KB for the query
    query = "Client Company K B.V."
    domain = "Tax"
    # Run the pipeline (non-streaming)
    answer, search = run_pipeline(
        query=query,
        files_context=files_context,
        chat_history=chat_history,
        stream=False,
        domain=domain,
        persona=None
    )
    # Check that both index and local KB are present in the merged search result
    kb_text = search.get("kb_text", "")
    assert "AZURE SEARCH RESULTS" in kb_text or "azure" in kb_text.lower(), "Index results missing in kb_text"
    assert "LOCAL KNOWLEDGE BASE" in kb_text or "local" in kb_text.lower(), "Local KB results missing in kb_text"
    # Optionally print for debug
    print("Merged kb_text:\n", kb_text)
    print("Citations:\n", search.get("citations", []))
    assert isinstance(answer, str)
    assert isinstance(search, dict)
