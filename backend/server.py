from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import jwt
import bcrypt
from emergentintegrations.llm.chat import LlmChat, UserMessage
import base64
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")
security = HTTPBearer()

JWT_SECRET = os.environ.get('JWT_SECRET', 'fallback-secret')
JWT_ALGORITHM = "HS256"
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    email: EmailStr
    name: str
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Agent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    description: str
    category: str
    prompt: str
    schedule: Optional[str] = None
    is_active: bool = True
    memory_scope: str = "conversation"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AgentCreate(BaseModel):
    name: str
    description: str
    category: str
    prompt: str
    schedule: Optional[str] = None
    memory_scope: str = "conversation"

class AgentRun(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_id: str
    user_id: str
    input_text: str
    output_text: str
    status: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Tool(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    category: str
    description: str
    icon: str
    is_active: bool = True

class AnalysisRequest(BaseModel):
    text: str
    analysis_type: Optional[str] = "general"

class ImageGenRequest(BaseModel):
    prompt: str

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("user_id")
        if user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        return User(**user)
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

@api_router.post("/auth/register")
async def register(user_data: UserCreate):
    existing = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed = bcrypt.hashpw(user_data.password.encode('utf-8'), bcrypt.gensalt())
    user = User(email=user_data.email, name=user_data.name)
    user_dict = user.model_dump()
    user_dict['password'] = hashed.decode('utf-8')
    user_dict['created_at'] = user_dict['created_at'].isoformat()
    
    await db.users.insert_one(user_dict)
    
    token = jwt.encode({"user_id": user.id}, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return {"token": token, "user": user}

@api_router.post("/auth/login")
async def login(credentials: UserLogin):
    user_doc = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not bcrypt.checkpw(credentials.password.encode('utf-8'), user_doc['password'].encode('utf-8')):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    user = User(**{k: v for k, v in user_doc.items() if k != 'password'})
    token = jwt.encode({"user_id": user.id}, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return {"token": token, "user": user}

@api_router.get("/auth/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@api_router.post("/intelligence/analyze")
async def analyze_intelligence(request: AnalysisRequest, current_user: User = Depends(get_current_user)):
    try:
        chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"intel-{current_user.id}", system_message="You are Vaelis, an advanced AI intelligence system.")
        chat.with_model("gemini", "gemini-3-pro-preview")
        
        prompt = f"Analyze the following text for {request.analysis_type}: {request.text}"
        msg = UserMessage(text=prompt)
        response = await chat.send_message(msg)
        
        return {"analysis": response, "type": request.analysis_type}
    except Exception as e:
        logger.error(f"Analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/agents")
async def get_agents(current_user: User = Depends(get_current_user)):
    agents = await db.agents.find({"user_id": current_user.id}, {"_id": 0}).to_list(1000)
    return agents

@api_router.post("/agents", response_model=Agent)
async def create_agent(agent_data: AgentCreate, current_user: User = Depends(get_current_user)):
    agent = Agent(**agent_data.model_dump(), user_id=current_user.id)
    agent_dict = agent.model_dump()
    agent_dict['created_at'] = agent_dict['created_at'].isoformat()
    await db.agents.insert_one(agent_dict)
    return agent

@api_router.get("/agents/{agent_id}")
async def get_agent(agent_id: str, current_user: User = Depends(get_current_user)):
    agent = await db.agents.find_one({"id": agent_id, "user_id": current_user.id}, {"_id": 0})
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent

@api_router.put("/agents/{agent_id}")
async def update_agent(agent_id: str, agent_data: AgentCreate, current_user: User = Depends(get_current_user)):
    result = await db.agents.update_one(
        {"id": agent_id, "user_id": current_user.id},
        {"$set": agent_data.model_dump()}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Agent not found")
    return {"message": "Agent updated"}

@api_router.delete("/agents/{agent_id}")
async def delete_agent(agent_id: str, current_user: User = Depends(get_current_user)):
    result = await db.agents.delete_one({"id": agent_id, "user_id": current_user.id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Agent not found")
    return {"message": "Agent deleted"}

@api_router.post("/agents/{agent_id}/run")
async def run_agent(agent_id: str, request: Dict[str, Any], current_user: User = Depends(get_current_user)):
    agent = await db.agents.find_one({"id": agent_id, "user_id": current_user.id}, {"_id": 0})
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    try:
        chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"agent-{agent_id}", system_message=agent['prompt'])
        chat.with_model("gemini", "gemini-3-pro-preview")
        
        msg = UserMessage(text=request.get('input', ''))
        response = await chat.send_message(msg)
        
        run = AgentRun(
            agent_id=agent_id,
            user_id=current_user.id,
            input_text=request.get('input', ''),
            output_text=response,
            status="completed"
        )
        run_dict = run.model_dump()
        run_dict['created_at'] = run_dict['created_at'].isoformat()
        await db.agent_runs.insert_one(run_dict)
        
        return {"output": response, "run_id": run.id}
    except Exception as e:
        logger.error(f"Agent run error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/agents/{agent_id}/history")
async def get_agent_history(agent_id: str, current_user: User = Depends(get_current_user)):
    runs = await db.agent_runs.find({"agent_id": agent_id, "user_id": current_user.id}, {"_id": 0}).to_list(100)
    return runs

@api_router.get("/tools")
async def get_tools(current_user: User = Depends(get_current_user)):
    tools_data = [
        {"id": "web-search", "name": "Web Search & Summarizer", "category": "web", "description": "Search and summarize web content", "icon": "Globe"},
        {"id": "credibility", "name": "Credibility Checker", "category": "web", "description": "Verify source credibility", "icon": "Shield"},
        {"id": "fact-check", "name": "Fact Checker", "category": "web", "description": "Verify factual claims", "icon": "CheckCircle"},
        {"id": "stock-analyzer", "name": "Stock Analyzer", "category": "finance", "description": "Analyze stock performance", "icon": "TrendingUp"},
        {"id": "portfolio", "name": "Portfolio Analyzer", "category": "finance", "description": "Optimize investment portfolio", "icon": "PieChart"},
        {"id": "crypto-scanner", "name": "Crypto Risk Scanner", "category": "finance", "description": "Scan crypto risks", "icon": "Bitcoin"},
        {"id": "wellness", "name": "Wellness Tracker", "category": "health", "description": "Track health metrics", "icon": "Heart"},
        {"id": "nutrition", "name": "Nutrition Analyzer", "category": "health", "description": "Analyze nutritional intake", "icon": "Apple"},
        {"id": "fitness", "name": "Fitness Planner", "category": "health", "description": "Create workout plans", "icon": "Dumbbell"},
        {"id": "learning-gap", "name": "Learning Gap Detector", "category": "education", "description": "Identify knowledge gaps", "icon": "BookOpen"},
        {"id": "resume", "name": "Resume Optimizer", "category": "career", "description": "Optimize resume for ATS", "icon": "FileText"},
        {"id": "career-path", "name": "Career Path Planner", "category": "career", "description": "Plan career progression", "icon": "Map"},
        {"id": "market-sizer", "name": "Market Sizer", "category": "business", "description": "Calculate TAM/SAM/SOM", "icon": "Target"},
        {"id": "swot", "name": "SWOT Analyzer", "category": "business", "description": "Generate SWOT analysis", "icon": "Grid"},
        {"id": "image-gen", "name": "Image Generator", "category": "creative", "description": "Generate images with AI", "icon": "Image"},
        {"id": "video-gen", "name": "Video Generator", "category": "creative", "description": "Generate videos", "icon": "Video"},
        {"id": "task-manager", "name": "Task Manager", "category": "productivity", "description": "Manage tasks and workflows", "icon": "ListTodo"},
        {"id": "goal-tracker", "name": "Goal Tracker", "category": "productivity", "description": "Track and achieve goals", "icon": "Flag"},
        {"id": "life-sim", "name": "Life Simulator", "category": "personal", "description": "Simulate life decisions", "icon": "Sparkles"},
        {"id": "decision-journal", "name": "Decision Journal", "category": "meta", "description": "Track decision outcomes", "icon": "BookMarked"},
    ]
    return tools_data

@api_router.post("/tools/image-gen/execute")
async def execute_image_gen(request: ImageGenRequest, current_user: User = Depends(get_current_user)):
    try:
        chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"img-{current_user.id}", system_message="You are an image generation assistant.")
        chat.with_model("gemini", "gemini-3-pro-image-preview").with_params(modalities=["image", "text"])
        
        msg = UserMessage(text=request.prompt)
        text, images = await chat.send_message_multimodal_response(msg)
        
        if images:
            return {"success": True, "images": images, "text": text}
        return {"success": False, "message": "No image generated"}
    except Exception as e:
        logger.error(f"Image gen error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/dashboard/stats")
async def get_dashboard_stats(current_user: User = Depends(get_current_user)):
    agents_count = await db.agents.count_documents({"user_id": current_user.id})
    runs_count = await db.agent_runs.count_documents({"user_id": current_user.id})
    
    return {
        "agents": agents_count,
        "runs": runs_count,
        "tools": 20,
        "intelligence_score": 87
    }

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()