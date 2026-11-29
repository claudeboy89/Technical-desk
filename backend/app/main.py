from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    agents,
    auth,
    bankroll,
    config,
    executions,
    health,
    operator_sessions,
    operators,
    opportunities,
    radar,
    scanner,
)
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(config.router)
app.include_router(operators.router)
app.include_router(agents.router)
app.include_router(opportunities.router)
app.include_router(executions.router)
app.include_router(bankroll.router)
app.include_router(scanner.router)
app.include_router(operator_sessions.router)
app.include_router(radar.router)
