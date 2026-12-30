from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles

from chat.controller.chatcontroller import chat_router
from chat.controller.HistoryController import history_route
from chat.controller.UserController import user_router
from heritage_controller import heritage_router
from trace_controller import trace_router
from admin_controller import admin_router
from debug_controller import debug_router


app = FastAPI(
    title="世界遗产时空图谱智能体",
    version="2.0.0",
    description="基于 UNESCO 世界遗产数据与 Neo4j 图谱的智能问答和可视化后端",
    docs_url=None,
)

# Swagger UI 使用项目内静态资源，不依赖外网 CDN
BASE_DIR = Path(__file__).resolve().parent
SWAGGER_UI_DIR = BASE_DIR / "static" / "swagger-ui"
app.mount(
    "/swagger-static",
    StaticFiles(directory=str(SWAGGER_UI_DIR)),
    name="swagger-static",
)


@app.get("/docs", include_in_schema=False)
def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Swagger UI",
        swagger_js_url="/swagger-static/swagger-ui-bundle.js",
        swagger_css_url="/swagger-static/swagger-ui.css",
        swagger_favicon_url="/swagger-static/favicon-32x32.png",
    )

# 前端可能运行在 8081（老师示例）或 8089（当前 Vite 配置）
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8081",
        "http://127.0.0.1:8081",
        "http://localhost:8089",
        "http://127.0.0.1:8089",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(history_route, prefix="/chat")
app.include_router(user_router)
app.include_router(heritage_router)
app.include_router(trace_router)
app.include_router(admin_router)
app.include_router(debug_router)


if __name__ == "__main__":
    import uvicorn as uv

    uv.run(
        app="main:app",
        host="localhost",
        port=8001,
        reload=True,
    )
