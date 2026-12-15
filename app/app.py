"""
Main entry point of the solution.
"""
from contextlib import asynccontextmanager

import uvicorn
from ecodev_core import engine
from fastapi import FastAPI
from fastapi import Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.db_model import SiteFeedback
from app.routers.analysis import router as analysis_router
from app.routers.read_api import router as read_api_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    """The feedback table the read API writes, created on a DB restored from a bundle dump."""
    SiteFeedback.__table__.create(engine, checkfirst=True)
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(analysis_router)
app.include_router(read_api_router)


@app.exception_handler(RequestValidationError)
async def feedback_bad_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """The front end's contract wants 400, not 422, for a bad feedback kind or message."""
    if request.url.path == "/api/feedback":
        return JSONResponse(status_code=400, content={"detail": error.errors()})
    return await request_validation_exception_handler(request, error)


### ROUTES ###


if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=8000)
