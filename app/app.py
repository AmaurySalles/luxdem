"""
Main entry point of the solution.
"""
from contextlib import asynccontextmanager

import uvicorn
from ecodev_core import engine
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.db_model import SiteFeedback
from app.routers.analysis import router as analysis_router
from app.routers.site import feedback_validation_error
from app.routers.site import router as site_router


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
app.include_router(site_router)
app.add_exception_handler(RequestValidationError, feedback_validation_error)


### ROUTES ###


if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=8000)
