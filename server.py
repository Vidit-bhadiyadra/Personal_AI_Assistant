
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from agent.agent import PersonalAgent

app = FastAPI(title="Personal AI Assistant API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

agent = PersonalAgent()


class ChatRequest(BaseModel):
    message: str


@app.get("/")
def home():
    return FileResponse("frontend/index.html")


@app.post("/chat")
def chat(request: ChatRequest):
    try:
        response = agent.run(request.message)

        return {
            "response": str(response),
            "status": "success"
        }

    except Exception as e:
        return {
            "response": str(e),
            "status": "error"
        }


app.mount(
    "/static",
    StaticFiles(directory="frontend"),
    name="static"
)
