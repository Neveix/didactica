import uvicorn
from fastapi import FastAPI

from .auth.router import router as auth_router

app = FastAPI()
app.include_router(auth_router)


def run_server():
    uvicorn.run(app)
