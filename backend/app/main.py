from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.scenarios import router as scenarios_router
from app.api.viewer import router as viewer_router

app = FastAPI(title="Scenario Generator API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scenarios_router)
app.include_router(viewer_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
