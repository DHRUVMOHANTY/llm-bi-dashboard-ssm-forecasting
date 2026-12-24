from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.analysis import router as analysis_router
from api.connectors import router as connectors_router
from api.dashboard import router as dashboard_router
from api.datasets import router as datasets_router
from api.forecast import router as forecast_router
from api.forecasting import router as forecasting_router
from api.generate import router as generate_router
from api.memos import router as memos_router
from api.presentations import router as presentations_router
from api.studio import router as studio_router
from api.studio_semantic import router as studio_semantic_router
from api.studio_session import router as studio_session_router
from api.workspace import router as workspace_router
from database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="AI BI Platform — Backend",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",  # alt dev port
        "http://frontend:3000",  # docker-to-docker
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router)
app.include_router(datasets_router)
app.include_router(analysis_router)
app.include_router(forecast_router)
app.include_router(forecasting_router)
app.include_router(generate_router)
app.include_router(presentations_router)
app.include_router(studio_router)
app.include_router(memos_router)
app.include_router(connectors_router)
app.include_router(studio_semantic_router)
app.include_router(studio_session_router)
app.include_router(workspace_router)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "backend", "version": "1.0.0"}
