# AskMyNotes - Backend

This backend implements the "AskMyNotes" subject-scoped study copilot using Python, FastAPI, and Langchain/LlamaIndex, backed by ChromaDB for local vector storage.

## Features Built
1. **Three-Subject Setup**: Create up to exactly 3 subjects. Notes (PDF/TXT) uploaded to a specific subject only affect queries internally in that subject. 
2. **Subject-Scoped Q&A**: Employs `Chroma` collections as namespaces. 
3. **Strict "Not Found" Handling**: Prompts strictly tell the LLM to output "Not found in your notes for [Subject]" if the retrieval lacks evidence. Further fallback checks in code ensure compliance.
4. **Grounded Responses**: Each Q&A response outputs an exactly matched Answer, Confidence (High/Medium/Low), List of Citations (Filename + Page), and Top 2 Snippets retrieved.
5. **Study Mode**: A fast query is made to random/summary chunks, and the LLM structures 5 MCQs and 3 short answers into a clean JSON structure, validated by Pydantic.
6. **Authentication**: Uses standard `OAuth2PasswordBearer` JWT tokens to secure endpoints. Login logic expects `username` and `password`. Users are stored in a local `users.json` for ease of hackathon demo.
6. **Authentication**: Uses standard `OAuth2PasswordBearer` JWT tokens to secure endpoints. Login logic expects `username` and `password`. Users are stored in a local `.json` for ease of hackathon demo.

## Getting Started

### 1. Requirements

- Python 3.9+
- Activated virtual environment `source venv/bin/activate`

### 2. Environment Variables

Create a `.env` file in this directory with either Google or OpenAI API keys:

```ini
# At least one must be provided for RAG to work.
GOOGLE_API_KEY="your_google_gemini_key_here"
OPENAI_API_KEY="your_openai_key_here"
```

### 3. Run the Server

```bash
uvicorn main:app --reload
```

### 4. API Endpoints
All endpoints are available at: `http://127.0.0.1:8000/docs` (Interactive Swagger UI).
- `POST /api/register` - Create a new user account.
- `POST /api/login` - Authenticate and get a JWT response.

The following endpoints require a valid JWT token via `Authorization: Bearer <token>` header:
- `POST /api/subjects` - Create a subject `{"name": "History"}`
- `POST /api/subjects/{id}/upload` - Upload PDF/TXT documents
- `POST /api/subjects/{id}/ask` - Ask Q&A `{"question": "What is..."}`
- `GET /api/subjects/{id}/study` - Generate 5 MCQs & 3 Short answers
