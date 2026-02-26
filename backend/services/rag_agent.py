import os
import json
from pydantic import ValidationError
from langchain.chat_models import init_chat_model
from langchain_core.prompts import PromptTemplate
from langchain_core.messages import SystemMessage, HumanMessage
from services.document_processor import get_vector_store
from models.schemas import AnswerResponse, StudyModeResponse, MCQ, ShortAnswer

# Use Google Gemini or OpenAI based on env keys
def get_llm():
    if os.getenv("GOOGLE_API_KEY"):
        return init_chat_model("gemini-1.5-pro", model_provider="google_genai", temperature=0)
    elif os.getenv("OPENAI_API_KEY"):
        return init_chat_model("gpt-4o", model_provider="openai", temperature=0)
    else:
        # Fallback to something for local mock
        return init_chat_model("gpt-4o-mini", model_provider="openai", temperature=0)

def extract_citations(docs):
    """
    Extracts citation references uniquely from source documents.
    """
    citations = set()
    for doc in docs:
        filename = doc.metadata.get("filename", "Unknown file")
        page = doc.metadata.get("page", "Unknown page")
        citations.add(f"{filename} - Page {page}")
    return list(citations)

async def ask_question(subject_id: str, subject_name: str, question: str) -> AnswerResponse:
    """
    Retrieves relevant context from the subject's VectorDB and generates an answer.
    Strictly enforces "Not found" if context is insufficient.
    """
    vector_store = get_vector_store(subject_id)
    retriever = vector_store.as_retriever(search_kwargs={"k": 4})
    
    docs = retriever.invoke(question)
    
    if not docs:
        return AnswerResponse(
            answer=f"Not found in your notes for {subject_name}",
            confidence="Low",
            citations=[],
            top_snippets=[]
        )
        
    context = "\n\n".join([f"Source: {doc.metadata.get('filename')} Base Page: {doc.metadata.get('page')}\nContent:\n{doc.page_content}" for doc in docs])

    system_prompt = f"""You are a helpful study assistant for the subject '{subject_name}'.
You MUST answer the user's question STRICTLY based on the provided context.
If the context does not contain sufficient information to answer the question, you MUST reply EXACTLY with:
"Not found in your notes for {subject_name}"
(Do not guess or fabricate information).

If you can answer it, provide a clear, detailed answer. Also provide a confidence level (High, Medium, Low) based on how well the context supports your answer.

Format your response as valid JSON with the following keys:
- "answer": The detailed answer or exactly the "Not found" string.
- "confidence": "High", "Medium", or "Low".

Context Context Context Context Context Context Context Context Context:
{context}
"""

    llm = get_llm()
    # Using JSON output format if supported by the model, otherwise instruct model to output valid json
    response = llm.invoke([
         SystemMessage(content=system_prompt),
         HumanMessage(content=question)
    ])
    
    response_content = response.content
    try:
        # Try to parse JSON from the response. Some LLMs wrap in markdown block.
        if "```json" in response_content:
            response_content = response_content.split("```json")[1].split("```")[0].strip()
        elif "```" in response_content:
            response_content = response_content.split("```")[1].strip()
            
        json_resp = json.loads(response_content)
        answer = json_resp.get("answer", "")
        confidence = json_resp.get("confidence", "Low")
    except Exception as e:
        # Fallback if LLM fails JSON
        answer = response_content
        confidence = "Low"

    # Enforce strict "Not found" handling even after generation
    if "Not found in your notes for" in answer or answer.strip() == "":
        return AnswerResponse(
            answer=f"Not found in your notes for {subject_name}",
            confidence="Low",
            citations=[],
            top_snippets=[]
        )

    return AnswerResponse(
        answer=answer,
        confidence=confidence,
        citations=extract_citations(docs),
        top_snippets=[doc.page_content[:200] + "..." for doc in docs][:2]  # Top 2 snippets
    )

async def generate_study_material(subject_id: str, subject_name: str) -> StudyModeResponse:
    """
    Generates EXACTLY 5 MCQs and 3 short-answer questions from the subject's vectors.
    """
    vector_store = get_vector_store(subject_id)
    # Get a random sample of chunks using a generic search to try and get good coverage
    docs = vector_store.similarity_search("core concepts overview summary important", k=8)
    
    if not docs:
         raise Exception("Not enough notes uploaded to generate study materials.")

    context = "\n\n".join([f"Source: {doc.metadata.get('filename')} \nContent:\n{doc.page_content}" for doc in docs])

    system_prompt = f"""You are a helpful study assistant for the subject '{subject_name}'.
You need to generate a study guide based STRICTLY on the provided following context chunks from the user's notes.

You must generate EXACTLY:
1. 5 multiple-choice questions (MCQs) with 4 options each, indicating the correct option, and a brief explanation.
2. 3 short-answer questions with model answers.

Output the result as a raw JSON object. Do not wrap it in markdown codeblocks. The JSON should match this structure:
{{
  "mcqs": [
    {{
      "question": "string",
      "options": ["string", "string", "string", "string"],
      "correct_option": "string",
      "explanation": "string"
    }}
  ],
  "short_answers": [
    {{
      "question": "string",
      "model_answer": "string"
    }}
  ]
}}

Context:
{context}
"""

    llm = get_llm()
    # It takes more context and generation time, so just let it do its thing.
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content="Generate the study materials.")
    ])
    
    response_content = response.content
    try:
        # Some models pad with json tags
        if "```json" in response_content:
            response_content = response_content.split("```json")[1].split("```")[0].strip()
        elif "```" in response_content:
            response_content = response_content.split("```")[1].strip()
            
        json_resp = json.loads(response_content)
        
        # Validate through Pydantic
        return StudyModeResponse(**json_resp)
        
    except Exception as e:
        print(f"Error parsing study materials JSON: {e}\nResponse: {response_content}")
        raise ValueError("Failed to generate valid study materials structure. Ensure the LLM followed JSON strictly.")
