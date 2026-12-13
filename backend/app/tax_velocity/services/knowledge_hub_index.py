"""
Azure AI Search index management for Knowledge Hub
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    VectorSearchProfile,
    HnswAlgorithmConfiguration,
    SimpleField,
    SearchableField,
)

from app.core.config import settings
from app.core.llm_client import embed_batch

logger = logging.getLogger(__name__)

KNOWLEDGE_HUB_INDEX = settings.AZ_SEARCH_INDEX_KNOWLEDGE_HUB or "knowledge_hub"
VECTOR_FIELD_NAME = settings.AZ_SEARCH_VECTOR_FIELD or "contentVector"
VECTOR_DIMENSION = settings.AZ_SEARCH_VECTOR_DIM or 3072  # text-embedding-3-large dimension


def _classify_index_error(error: Exception | str) -> tuple[str, str]:
    text = str(error)
    lowered = text.lower()
    if any(phrase in lowered for phrase in ("403", "forbidden", "permission", "not authorized", "unauthorized")):
        return "index_permission", "Azure Search key does not have indexing permissions."
    if any(phrase in lowered for phrase in ("401", "api key", "credential", "doesn't match")):
        return "search_auth", "Azure Search authentication failed."
    if any(phrase in lowered for phrase in ("not found", "no such index", "index does not exist")):
        return "index_missing", "Knowledge Hub Azure Search index was not found."
    return "index_upload_failed", "Azure Search indexing failed."


class KnowledgeHubIndexManager:
    """Manager for Knowledge Hub Azure Search index"""
    
    def __init__(self):
        self.endpoint = str(settings.AZ_SEARCH_ENDPOINT) if settings.AZ_SEARCH_ENDPOINT else None
        self.api_key = settings.AZ_SEARCH_API_KEY
        self.index_name = settings.AZ_SEARCH_INDEX_KNOWLEDGE_HUB or KNOWLEDGE_HUB_INDEX
        self.vector_field_name = settings.AZ_SEARCH_VECTOR_FIELD or VECTOR_FIELD_NAME
        self.last_error_code: Optional[str] = None
        self.last_error_message: Optional[str] = None
        
        if not self.endpoint or not self.api_key:
            logger.warning("Azure Search credentials not configured. Knowledge Hub will not function.")
            self._client = None
            self._index_client = None
        else:
            credential = AzureKeyCredential(self.api_key)
            self._client = SearchClient(self.endpoint, self.index_name, credential)
            self._index_client = SearchIndexClient(self.endpoint, credential)

    def _set_error(self, code: str, message: str) -> None:
        self.last_error_code = code
        self.last_error_message = message
    
    def is_configured(self) -> bool:
        """Check if Azure Search is properly configured"""
        return self._client is not None
    
    def create_index_if_not_exists(self) -> bool:
        """
        Create the knowledge_hub index if it doesn't exist
        
        Returns:
            True if index was created or already exists, False on error
        """
        if not self.is_configured():
            self._set_error("search_not_configured", "Azure Search is not configured.")
            logger.error("Azure Search not configured")
            return False
        
        try:
            # Check if index exists
            try:
                self._index_client.get_index(self.index_name)
                logger.info(f"Index '{self.index_name}' already exists")
                return True
            except Exception:
                # Index doesn't exist, create it
                pass
            
            # Define index schema
            fields = [
                SimpleField(
                    name="id",
                    type=SearchFieldDataType.String,
                    key=True,
                    filterable=True,
                ),
                SimpleField(
                    name="document_id",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SimpleField(
                    name="chunk_id",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SearchableField(
                    name="chunk_text",
                    type=SearchFieldDataType.String,
                    searchable=True,
                ),
                SearchField(
                    name=VECTOR_FIELD_NAME,
                    type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                    searchable=True,
                    vector_search_dimensions=VECTOR_DIMENSION,
                    vector_search_profile_name="myHnswProfile",
                ),
                SimpleField(
                    name="domains",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    filterable=True,
                ),
                SimpleField(
                    name="original_filename",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SimpleField(
                    name="uploader_id",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SimpleField(
                    name="upload_date",
                    type=SearchFieldDataType.DateTimeOffset,
                    filterable=True,
                    sortable=True,
                ),
                SearchableField(
                    name="summary",
                    type=SearchFieldDataType.String,
                    searchable=True,
                ),
                SimpleField(
                    name="chunk_index",
                    type=SearchFieldDataType.Int32,
                    filterable=True,
                ),
                SimpleField(
                    name="total_chunks",
                    type=SearchFieldDataType.Int32,
                    filterable=True,
                ),
            ]
            
            # Configure vector search
            vector_search = VectorSearch(
                algorithms=[
                    HnswAlgorithmConfiguration(name="myHnsw")
                ],
                profiles=[
                    VectorSearchProfile(
                        name="myHnswProfile",
                        algorithm_configuration_name="myHnsw",
                    )
                ],
            )
            
            # Create index
            index = SearchIndex(
                name=self.index_name,
                fields=fields,
                vector_search=vector_search,
            )
            
            self._index_client.create_index(index)
            logger.info(f"Successfully created index '{self.index_name}'")
            return True
            
        except Exception as e:
            code, message = _classify_index_error(e)
            self._set_error(code, message)
            logger.error(f"Failed to create index: {e}")
            return False
    
    def index_document_chunks(
        self,
        document_id: str,
        chunks: List[str],
        domains: List[str],
        uploader_id: str,
        original_filename: str,
        summary: str,
    ) -> bool:
        """
        Index document chunks with embeddings into Azure Search
        
        Args:
            document_id: Unique document identifier
            chunks: List of text chunks
            domains: List of domain tags
            uploader_id: User who uploaded the document
            original_filename: Original filename
            summary: Document summary
        
        Returns:
            True if successful, False otherwise
        """
        if not self.is_configured():
            self._set_error("search_not_configured", "Azure Search is not configured.")
            logger.error("Azure Search not configured")
            return False
        
        try:
            self.last_error_code = None
            self.last_error_message = None
            documents = []
            upload_date = datetime.utcnow().isoformat() + "Z"
            vector_field_name = getattr(self, "vector_field_name", VECTOR_FIELD_NAME)
            try:
                embeddings = embed_batch(chunks)
            except Exception as e:
                logger.error(f"Failed to generate embeddings for document chunks: {e}")
                return False
            
            for idx, chunk in enumerate(chunks):
                try:
                    embedding = embeddings[idx]
                except Exception:
                    logger.error(f"Missing embedding for chunk {idx}")
                    continue
                if not embedding:
                    logger.error(f"Empty embedding for chunk {idx}")
                    continue
                
                doc = {
                    "id": f"{document_id}_chunk_{idx}",
                    "document_id": document_id,
                    "chunk_id": f"chunk_{idx}",
                    "chunk_text": chunk,
                    vector_field_name: embedding,
                    "domains": domains,
                    "original_filename": original_filename,
                    "uploader_id": uploader_id,
                    "upload_date": upload_date,
                    "summary": summary,
                    "chunk_index": idx,
                    "total_chunks": len(chunks),
                }
                documents.append(doc)
            
            if not documents:
                logger.error("No valid documents to index")
                return False
            
            # Upload documents in batches of 100
            batch_size = 100
            failed_keys: List[str] = []
            for i in range(0, len(documents), batch_size):
                batch = documents[i:i + batch_size]
                result = self._client.upload_documents(documents=batch)
                
                # Check for failures
                for item in result:
                    if not item.succeeded:
                        failed_keys.append(str(item.key))
                        logger.error(f"Failed to index document {item.key}: {item.error_message}")
            
            if failed_keys:
                self._set_error(
                    "index_upload_failed",
                    f"Azure Search failed to index {len(failed_keys)} document chunk(s).",
                )
                return False
            
            logger.info(f"Successfully indexed {len(documents)} chunks for document {document_id}")
            return True
            
        except Exception as e:
            code, message = _classify_index_error(e)
            self._set_error(code, message)
            logger.error(f"Failed to index document chunks: {e}")
            return False
    
    def delete_document(self, document_id: str, uploader_id: str) -> bool:
        """
        Delete all chunks for a document
        
        Args:
            document_id: Document ID to delete
            uploader_id: User ID for authorization check
        
        Returns:
            True if successful, False otherwise
        """
        if not self.is_configured():
            self._set_error("search_not_configured", "Azure Search is not configured.")
            logger.error("Azure Search not configured")
            return False
        
        try:
            # Search for all chunks of this document
            filter_query = f"document_id eq '{document_id}' and uploader_id eq '{uploader_id}'"
            results = self._client.search(
                search_text="*",
                filter=filter_query,
                select=["id"],
            )
            
            doc_ids = [{"id": result["id"]} for result in results]
            
            if not doc_ids:
                logger.warning(f"No chunks found for document {document_id}")
                return False
            
            # Delete documents
            result = self._client.delete_documents(documents=doc_ids)
            
            logger.info(f"Deleted {len(doc_ids)} chunks for document {document_id}")
            return True
            
        except Exception as e:
            code, message = _classify_index_error(e)
            self._set_error(code, message)
            logger.error(f"Failed to delete document: {e}")
            return False
    
    def search_user_documents(self, uploader_id: str) -> List[Dict[str, Any]]:
        """
        Get all documents uploaded by a specific user
        
        Args:
            uploader_id: User ID
        
        Returns:
            List of document metadata
        """
        if not self.is_configured():
            return []
        
        try:
            filter_query = f"uploader_id eq '{uploader_id}'"
            results = self._client.search(
                search_text="*",
                filter=filter_query,
                select=["document_id", "original_filename", "domains", "upload_date", "summary", "total_chunks"],
                top=1000,
            )
            
            # Group by document_id (only get first chunk of each document)
            seen_docs = set()
            documents = []
            
            for result in results:
                doc_id = result.get("document_id")
                if doc_id not in seen_docs:
                    seen_docs.add(doc_id)
                    documents.append({
                        "document_id": doc_id,
                        "filename": result.get("original_filename"),
                        "domains": result.get("domains", []),
                        "upload_date": result.get("upload_date"),
                        "summary": result.get("summary"),
                        "chunk_count": result.get("total_chunks", 0),
                    })
            
            return documents
            
        except Exception as e:
            logger.error(f"Failed to search user documents: {e}")
            return []


# Global instance
knowledge_hub_index = KnowledgeHubIndexManager()
