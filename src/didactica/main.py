import uvicorn
from fastapi import FastAPI

from didactica.logging_config import setup_logging

from .auth.router import router as auth_router
from .chat.router import router as chat_router

setup_logging()
app = FastAPI()
app.include_router(auth_router)
app.include_router(chat_router)


def run_server():
    uvicorn.run(app)
