import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from tokenote.engines import load_engines, parse_langs
from tokenote.schemas import (
    ErrorResponse,
    TokenizeRequest,
    TokenizeResponse,
    TokenizeResult,
)
from tokenote.text import InvalidTextError, check_texts


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # 启动时加载全部引擎，完成后才开始接收请求
    app.state.engines = load_engines(parse_langs(os.environ.get("LANGS", "ja,en,zh,ko")))
    yield


app = FastAPI(title="Tokenote", lifespan=lifespan)


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


# FastAPI 默认返回 422 和 {"detail": ...}，这里统一成 400 和 {"error": ...}
@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0]
    if first["type"] == "json_invalid":
        return _error(400, "请求体不是合法 JSON")
    location = ".".join(str(part) for part in first["loc"])
    return _error(400, f"请求无效: {location}: {first['msg']}")


@app.exception_handler(InvalidTextError)
async def handle_invalid_text(_: Request, exc: InvalidTextError) -> JSONResponse:
    return _error(400, str(exc))


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        {"error": exc.detail}, status_code=exc.status_code, headers=exc.headers
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, __: Exception) -> JSONResponse:
    return _error(500, "internal error")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


# 用同步函数，让 FastAPI 放进线程池执行，避免分词阻塞事件循环
@app.post(
    "/v1/tokenize",
    responses={400: {"model": ErrorResponse}},
    response_model_exclude_none=True,
)
def tokenize(body: TokenizeRequest, request: Request) -> TokenizeResponse:
    engine = request.app.state.engines.get(body.lang)
    if engine is None:
        raise HTTPException(400, f"语言未启用: {body.lang}")
    check_texts(body.texts)
    return TokenizeResponse(
        engine=engine.name,
        engine_version=engine.version,
        results=[
            TokenizeResult(tokens=tokens)
            for tokens in engine.tokenize(body.texts, body.options)
        ],
    )
