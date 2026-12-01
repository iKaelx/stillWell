import chromadb

from config.settings import CHROMA_DIR


class SemanticMemory:

    def __init__(self):

        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

        self.collection = (
            self.client.get_or_create_collection(
                name="personal_memories"
            )
        )

    # ========================================================
    # ADD MEMORY
    # ========================================================

    def add_memory(
        self,
        memory_id: str,
        content: str,
        metadata: dict | None = None
    ):

        self.collection.upsert(

            ids=[memory_id],

            documents=[content],

            metadatas=[
                metadata or {}
            ]
        )

    # ========================================================
    # SEARCH MEMORY
    # ========================================================

    def search(
        self,
        query: str,
        limit: int = 5
    ):

        results = self.collection.query(

            query_texts=[query],

            n_results=limit
        )

        return results

    # ========================================================
    # DELETE MEMORY
    # ========================================================

    def delete_memory(
        self,
        memory_id: str
    ):

        self.collection.delete(
            ids=[memory_id]
        )

    # ========================================================
    # COUNT
    # ========================================================

    def count(self):

        return self.collection.count()