import os
from tempfile import NamedTemporaryFile
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from fastapi import UploadFile

# Use Google embeddings by default if GOOGLE_API_KEY is present, else OpenAI
# For a hackathon, we can instantiate embeddings lazily based on available keys
def get_embeddings():
    if os.getenv("GOOGLE_API_KEY"):
        return GoogleGenerativeAIEmbeddings(model="models/embedding-001")
    elif os.getenv("OPENAI_API_KEY"):
        return OpenAIEmbeddings()
    else:
        # Fallback or stub for local dev if no key
        from langchain_community.embeddings import FakeEmbeddings
        return FakeEmbeddings(size=768)

VECTOR_STORE_DIR = "./chroma_db"

def get_vector_store(subject_id: str):
    """
    Returns a Chroma vector store restricted to a specific subject (collection).
    Each subject gets its own collection for strict subject-scoping.
    """
    embeddings = get_embeddings()
    return Chroma(
        collection_name=f"subject_{subject_id}",
        embedding_function=embeddings,
        persist_directory=VECTOR_STORE_DIR
    )

async def process_and_store_document(file: UploadFile, subject_id: str):
    """
    Saves the upload temporarily, parses it (PDF/TXT), chunks it,
    and stores it in the subject-specific VectorDB.
    """
    # Create a temporary file to save the uploaded content
    suffix = ".pdf" if file.filename.endswith(".pdf") else ".txt"
    
    with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        content = await file.read()
        temp_file.write(content)
        temp_path = temp_file.name

    try:
        # Load the document
        docs = []
        if suffix == ".pdf":
            loader = PyPDFLoader(temp_path)
            docs = loader.load()
        else:
            loader = TextLoader(temp_path, encoding='utf-8')
            docs = loader.load()
            
        # Add filename to metadata
        for doc in docs:
            doc.metadata["filename"] = file.filename
            if "page" not in doc.metadata and suffix == ".txt":
                doc.metadata["page"] = 1 # TXT files don't technically have pages

        # Split the document into chunks
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000, 
            chunk_overlap=200,
            add_start_index=True 
        )
        splits = text_splitter.split_documents(docs)

        # Vector Store initialization & insertion
        vectorstore = get_vector_store(subject_id)
        vectorstore.add_documents(documents=splits)
        
        return {"filename": file.filename, "chunks_added": len(splits)}

    finally:
        os.remove(temp_path)

def check_subject_exists(subject_id: str) -> bool:
    """
    Quick check if a collection exists or is empty.
    Returns True if exists and has > 0 documents.
    """
    try:
        vector_store = get_vector_store(subject_id)
        return vector_store._collection.count() > 0
    except Exception:
        return False
