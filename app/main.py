from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.utils.logger import logger

from app.routes import users, notes

app = FastAPI(
    title="Notes API",
    description="A production-ready Notes API with sharing and history capabilities.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    logger.info("Notes API Server started successfully!")

app.include_router(users.router)
app.include_router(notes.router)


@app.get("/health", tags=["System"])
def health_check():
    """Public endpoint to verify the API is running."""
    return {"status": "healthy"}

@app.get("/about", tags=["System"])
def about_info():
    return {
        "name": "Prarabdha Pandey", 
        "email": "[EMAIL_ADDRESS]",
        "my_features": {
            "Note History": "Stores previous versions of notes before updates, allowing users to view edit history and recover information."
        }
    }
