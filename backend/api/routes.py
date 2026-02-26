import os
import json
import uuid
from typing import List, Annotated
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from models.schemas import SubjectCreate, SubjectResponse, QuestionRequest, AnswerResponse, StudyModeResponse, UserCreate, UserResponse, Token, TokenData
from services.document_processor import process_and_store_document, check_subject_exists
from services.rag_agent import ask_question, generate_study_material
from services.auth import verify_password, get_password_hash, create_access_token, SECRET_KEY, ALGORITHM

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login")

SUBJECTS_FILE = "subjects.json"
USERS_FILE = "users.json"

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r") as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f)

async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except JWTError:
        raise credentials_exception
    
    users = load_users()
    if token_data.username not in users:
        raise credentials_exception
    return users[token_data.username]

@router.post("/register", response_model=UserResponse)
async def register(user: UserCreate):
    users = load_users()
    if user.username in users:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    hashed_password = get_password_hash(user.password)
    user_id = str(uuid.uuid4())
    
    users[user.username] = {
        "id": user_id,
        "username": user.username,
        "hashed_password": hashed_password
    }
    save_users(users)
    return {"id": user_id, "username": user.username}

@router.post("/login", response_model=Token)
async def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    users = load_users()
    user = users.get(form_data.username)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    
    if not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(status_code=400, detail="Incorrect username or password")
        
    access_token = create_access_token(data={"sub": user["username"]})
    return {"access_token": access_token, "token_type": "bearer"}

def load_subjects():
    if os.path.exists(SUBJECTS_FILE):
        with open(SUBJECTS_FILE, "r") as f:
            return json.load(f)
    return {}

def save_subjects(subjects):
    with open(SUBJECTS_FILE, "w") as f:
        json.dump(subjects, f)

@router.get("/subjects", response_model=List[SubjectResponse])
async def list_subjects(current_user: Annotated[dict, Depends(get_current_user)]):
    subjects = load_subjects()
    return [{"id": k, "name": v} for k, v in subjects.items()]

@router.post("/subjects", response_model=SubjectResponse)
async def create_subject(subject_in: SubjectCreate, current_user: Annotated[dict, Depends(get_current_user)]):
    subjects = load_subjects()
    
    # Enforce exactly 3 subjects max (Requirement 1)
    if len(subjects) >= 3:
        raise HTTPException(status_code=400, detail="Maximum of exactly 3 subjects allowed.")
        
    for v in subjects.values():
        if v.lower() == subject_in.name.lower():
            raise HTTPException(status_code=400, detail="Subject already exists.")
            
    subject_id = str(uuid.uuid4())
    subjects[subject_id] = subject_in.name
    save_subjects(subjects)
    
    return {"id": subject_id, "name": subject_in.name}

@router.post("/subjects/{subject_id}/upload")
async def upload_notes(subject_id: str, files: List[UploadFile] = File(...), current_user: Annotated[dict, Depends(get_current_user)] = None):
    subjects = load_subjects()
    if subject_id not in subjects:
        raise HTTPException(status_code=404, detail="Subject not found.")
        
    results = []
    for file in files:
        if not (file.filename.endswith(".pdf") or file.filename.endswith(".txt")):
            continue # Skip unsupported
            
        res = await process_and_store_document(file, subject_id)
        results.append(res)
        
    return {"message": "Files processed and indexed successfully", "results": results}

@router.post("/subjects/{subject_id}/ask", response_model=AnswerResponse)
async def ask_subject_question(subject_id: str, request: QuestionRequest, current_user: Annotated[dict, Depends(get_current_user)] = None):
    subjects = load_subjects()
    if subject_id not in subjects:
        raise HTTPException(status_code=404, detail="Subject not found.")
        
    if not check_subject_exists(subject_id):
        raise HTTPException(status_code=400, detail="No notes uploaded for this subject yet.")
        
    subject_name = subjects[subject_id]
    answer_res = await ask_question(subject_id, subject_name, request.question)
    return answer_res

@router.get("/subjects/{subject_id}/study", response_model=StudyModeResponse)
async def get_study_material(subject_id: str, current_user: Annotated[dict, Depends(get_current_user)] = None):
    subjects = load_subjects()
    if subject_id not in subjects:
        raise HTTPException(status_code=404, detail="Subject not found.")
        
    if not check_subject_exists(subject_id):
        raise HTTPException(status_code=400, detail="No notes uploaded for this subject yet.")
        
    subject_name = subjects[subject_id]
    try:
        study_res = await generate_study_material(subject_id, subject_name)
        return study_res
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
