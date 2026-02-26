from pydantic import BaseModel
from typing import List, Optional

class UserCreate(BaseModel):
    username: str
    password: str

class UserResponse(BaseModel):
    id: str
    username: str

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class SubjectCreate(BaseModel):
    name: str

class SubjectResponse(BaseModel):
    id: str
    name: str

class QuestionRequest(BaseModel):
    question: str

class AnswerResponse(BaseModel):
    answer: str
    confidence: str # High/Medium/Low
    citations: List[str] # Format: filename + page
    top_snippets: List[str]

class MCQ(BaseModel):
    question: str
    options: List[str]
    correct_option: str
    explanation: str

class ShortAnswer(BaseModel):
    question: str
    model_answer: str

class StudyModeResponse(BaseModel):
    mcqs: List[MCQ]
    short_answers: List[ShortAnswer]
