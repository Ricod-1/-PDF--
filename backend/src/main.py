import asyncio
import json
import logging
from urllib.parse import urlencode

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .routers.resume import router as resume_router
from .services.cache import close_redis

# 日志配置
logging.basicConfig(
    level=logging.INFO if settings.FC_DEBUG else logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="AI 简历分析系统",
    description="上传 PDF 简历，自动提取关键信息并与岗位需求匹配评分",
    version="1.0.0",
)

# CORS —— 允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(resume_router)


@app.on_event("shutdown")
async def shutdown():
    await close_redis()


# ========================
# 阿里云函数计算 (FC) 入口
# ========================

# 方式一：Custom Container 运行时（推荐）
#   使用 Dockerfile 构建镜像，FC 直接运行 uvicorn，handler = app
#   部署：docker build + push + FC 创建应用
#
# 方式二：Python 运行时（本文 handler）
#   通过 s deploy 部署到 FC Python 3.12 运行时
#   将 FC HTTP 事件桥接到 FastAPI ASGI 应用

async def _dispatch_asgi(scope, receive, send):
    """FastAPI ASGI 分发入口。"""
    await app(scope, receive, send)


def handler(event, context):
    """阿里云函数计算 Python 运行时入口。

    将 FC HTTP 触发器事件转换为 ASGI 请求，由 FastAPI 处理。
    """
    # 解析 FC3.0 HTTP 触发器事件格式
    # 典型结构: { version, rawPath, headers, queryParameters, body, isBase64Encoded, requestContext: { http: { method, path } } }
    try:
        if isinstance(event, bytes):
            evt = json.loads(event.decode("utf-8"))
        elif isinstance(event, str):
            evt = json.loads(event)
        else:
            evt = event or {}
    except (json.JSONDecodeError, TypeError):
        evt = {}

    request_context = evt.get("requestContext") or {}
    http_info = request_context.get("http") if isinstance(request_context, dict) else {}

    method = "GET"
    path = "/"
    if isinstance(http_info, dict):
        method = (http_info.get("method") or "GET").upper()
        path = http_info.get("path") or "/"
    # fallback: 使用顶层字段
    if path == "/":
        path = evt.get("rawPath") or evt.get("path") or "/"
    if method == "GET":
        method = (evt.get("httpMethod") or "GET").upper()

    body_str = str(evt.get("body") or "")
    if evt.get("isBase64Encoded"):
        import base64
        body_bytes = base64.b64decode(body_str)
    else:
        body_bytes = body_str.encode("utf-8")

    qs = urlencode(evt.get("queryParameters") or {})
    raw_headers = evt.get("headers") or {}

    headers = [
        (k.lower().encode(), str(v).encode())
        for k, v in raw_headers.items()
    ]

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "path": path,
        "raw_path": path.encode(),
        "query_string": qs.encode(),
        "headers": headers,
        "client": ("0.0.0.0", 0),
        "server": None,
    }

    response_status = [200]
    response_headers = [[]]
    response_body = []

    async def receive():
        return {"type": "http.request", "body": body_bytes, "more_body": False}

    async def send(event):
        if event["type"] == "http.response.start":
            response_status[0] = event["status"]
            response_headers[0] = [
                (k.decode(), v.decode()) for k, v in event.get("headers", [])
            ]
        elif event["type"] == "http.response.body":
            response_body.append(event.get("body", b""))

    # 兼容 FC 环境中可能已有事件循环的情况
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None:
        asyncio.run(_dispatch_asgi(scope, receive, send))
    else:
        loop.run_until_complete(_dispatch_asgi(scope, receive, send))

    return {
        "statusCode": response_status[0],
        "headers": dict(response_headers[0]),
        "body": b"".join(response_body).decode("utf-8"),
    }


# 默认入口：Custom Container 使用 uvicorn src.main:app
# Python 运行时使用 template.yml 中配置的 Handler: src.main.handler
