import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import settings
from app.database import Base, engine
from app.logging_config import get_logger, setup_logging
from app.metrics import metrics_response
from app.middleware.metrics import MetricsMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware
from app.redis_client import redis_client
from app.routers import auth, comments, projects, stats, tasks, ws

startup_logger = get_logger("taskflow.startup")
health_logger = get_logger("taskflow.health")


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    last_error = None
    for attempt in range(30):
        try:
            Base.metadata.create_all(bind=engine)
            last_error = None
            break
        except Exception as exc:
            last_error = exc
            startup_logger.warning("连数据库失败，第 %s 次重试: %s", attempt + 1, exc)
            time.sleep(2)
    if last_error is not None:
        startup_logger.error("启动失败: %s", last_error)
        raise last_error
    startup_logger.info("TaskFlow 启动完成")
    yield
    startup_logger.info("TaskFlow 关闭")


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(MetricsMiddleware)
app.add_middleware(RateLimitMiddleware, limit=120, window_seconds=60)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")
app.include_router(comments.router, prefix="/api/v1")
app.include_router(stats.router, prefix="/api/v1")
app.include_router(ws.router, prefix="/api/v1")

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/metrics")
def metrics():
    body, content_type = metrics_response()
    return Response(content=body, media_type=content_type)


@app.get("/health")
def health_check():
    db_ok = False
    redis_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    try:
        redis_ok = redis_client.ping()
    except Exception:
        pass

    healthy = db_ok and redis_ok
    if not healthy:
        health_logger.warning("health 检查异常 db=%s redis=%s", db_ok, redis_ok)
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "ok" if healthy else "degraded",
            "database": db_ok,
            "redis": redis_ok,
        },
    )


@app.get("/")
def root():
    return FileResponse(STATIC_DIR / "index.html")
