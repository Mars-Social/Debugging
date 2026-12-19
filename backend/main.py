import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes.analysis import get_exchange_service
from backend.api.routes.analysis import router as analysis_router
from backend.api.routes.community import router as community_router
from backend.api.routes.portfolio import router as portfolio_router
from backend.api.routes.strategy import router as strategy_router
from backend.api.routes.terminal import router as terminal_router
from backend.market_movers import router as market_movers_router
from backend.news_service import router as news_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("DebuggingEngine.Main")


def _get_allowed_origins() -> list[str]:
    env_origins = os.getenv("CORS_ALLOW_ORIGINS", "")
    if env_origins.strip():
        return [origin.strip() for origin in env_origins.split(",") if origin.strip()]
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Duke nisur serverin backend të platformës Debugging...")
    exchange_service = get_exchange_service()
    try:
        await exchange_service.initialize()
        logger.info("Lidhja me CCXT Gateway dhe tregjet u ngarkuan me sukses në lifespan.")
    except Exception as e:
        logger.error(f"Dështoi inicializimi i bursës gjatë startup-it: {e}")

    yield

    logger.info("Duke mbyllur shërbimet e platformës Debugging...")
    try:
        await exchange_service.close()
        logger.info("Lidhja e CCXT Exchange u mbyll me sukses.")
    except Exception as e:
        logger.error(f"Gabim gjatë mbylljes së bursës në shutdown: {e}")


app = FastAPI(
    title="Debugging AI Fintech SaaS Platform",
    description="Backend enterprise për analizë të avancuar të tregut, SMC, RAG dhe Social Trading.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analysis_router)
app.include_router(community_router)
app.include_router(market_movers_router)
app.include_router(news_router)
app.include_router(strategy_router)
app.include_router(terminal_router)
app.include_router(portfolio_router)


@app.get("/", tags=["Root"])
def root():
    return {
        "status": "success",
        "message": "Debugging AI Fintech SaaS Backend po punon me sukses!",
        "version": "2.0.0",
    }


@app.get("/health", tags=["Health"])
def health():
    exchange_service = get_exchange_service()
    return {
        "status": "ok",
        "exchange": exchange_service.exchange_id,
        "markets_loaded": exchange_service._markets_loaded,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
