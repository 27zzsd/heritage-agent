"""管理员接口：密码登录 + 世界遗产图谱增删改查。

- 管理员密码只在本机 backend/.env 的 ADMIN_PASSWORD；
- 登录成功签发 role=admin 的独立 JWT；
- 普通用户 JWT 不能访问 /admin/* 写接口；
- 写操作只作用于当前连接的独立 heritage 数据库。
"""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ai.heritage_admin import (
    HeritageConflict,
    HeritageNotFound,
    create_heritage,
    delete_heritage,
    empty_trash,
    get_admin_meta,
    import_heritages,
    list_trash,
    purge_heritage,
    restore_heritage,
    update_heritage,
)
from ai.heritage_extract import extract_heritage_fields
from ai.heritage_queries import export_heritages, filter_heritages
from common.security import (
    ADMIN_PASSWORD,
    create_admin_token,
    get_current_admin,
)


admin_router = APIRouter(prefix="/admin", tags=["管理员数据管理"])


class AdminLoginRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=255)


class HeritageWriteRequest(BaseModel):
    id: Optional[str] = Field(None, description="新增时必填；修改时使用路径 id")
    name_zh: Optional[str] = None
    name_en: Optional[str] = None
    year_inscribed: Optional[int] = None
    category_code: Optional[str] = None
    region: Optional[str] = None
    countries: list[str] = Field(default_factory=list)
    criteria_codes: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    lat: Optional[float] = None
    lng: Optional[float] = None
    danger: bool = False
    area_hectares: Optional[float] = None
    description_zh: Optional[str] = None
    description_en: Optional[str] = None
    source_url: Optional[str] = None


class HeritageImportRequest(BaseModel):
    items: list[dict] = Field(default_factory=list)
    dry_run: bool = False


class HeritageExtractRequest(BaseModel):
    name: str = Field(default="", max_length=200)
    text: str = Field(..., min_length=1, max_length=10000)


@admin_router.post("/login", summary="管理员密码登录")
def admin_login(request: AdminLoginRequest):
    if not ADMIN_PASSWORD:
        raise HTTPException(status_code=503, detail="管理员密码未配置")
    if not secrets.compare_digest(request.password, ADMIN_PASSWORD):
        raise HTTPException(status_code=401, detail="管理员密码错误")
    token = create_admin_token()
    return {
        "code": 200,
        "msg": "管理员验证成功",
        "data": {
            "access_token": token,
            "token_type": "bearer",
            "role": "admin",
        },
    }


@admin_router.get("/meta", summary="管理员表单元数据")
def admin_meta(current_admin: dict = Depends(get_current_admin)):
    try:
        return {"code": 200, "msg": "查询成功", "data": get_admin_meta()}
    except Exception as exc:
        print(f"[admin] meta 查询失败：{type(exc).__name__}")
        return {"code": 500, "msg": "查询图谱元数据失败", "data": None}


@admin_router.get("/heritages", summary="管理员检索遗产")
def admin_list_heritages(
    keyword: Optional[str] = None,
    country: Optional[str] = None,
    category: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    test_only: bool = False,
    limit: int = Query(100, ge=1, le=100),
    current_admin: dict = Depends(get_current_admin),
):
    try:
        data = filter_heritages(
            country=country,
            category=category,
            start_year=start_year,
            end_year=end_year,
            limit=limit,
            keyword=keyword,
            test_only=test_only,
        )
        return {"code": 200, "msg": "查询成功", "data": data}
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] list 查询失败：{type(exc).__name__}")
        return {"code": 500, "msg": "查询图谱失败", "data": None}


@admin_router.post("/heritages", summary="新增世界遗产")
def admin_create_heritage(
    request: HeritageWriteRequest,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        data = create_heritage(request.model_dump())
        return {"code": 200, "msg": "新增成功", "data": data}
    except HeritageConflict as exc:
        return {"code": 409, "msg": str(exc), "data": None}
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] create 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "新增遗产失败，请检查数据或 Neo4j", "data": None}


@admin_router.get("/heritages/export", summary="导出当前筛选结果（可重新导入）")
def admin_export_heritages(
    keyword: Optional[str] = None,
    country: Optional[str] = None,
    category: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = Query(2000, ge=1, le=3000),
    test_only: bool = False,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        data = export_heritages(
            country=country,
            category=category,
            start_year=start_year,
            end_year=end_year,
            keyword=keyword,
            limit=limit,
            test_only=test_only,
        )
        return {"code": 200, "msg": "导出数据准备完成", "data": data}
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] export 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "导出失败，请检查 Neo4j", "data": None}


@admin_router.post("/heritages/extract", summary="从介绍文字自动识别遗产字段")
def admin_extract_heritage(
    request: HeritageExtractRequest,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        data = extract_heritage_fields(request.name, request.text)
        return {"code": 200, "msg": "识别完成", "data": data}
    except Exception as exc:
        print(f"[admin] extract 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {
            "code": 500,
            "msg": "自动识别失败，可以只填写名称和介绍后保存",
            "data": None,
        }


@admin_router.post("/heritages/import", summary="批量校验/导入世界遗产")
def admin_import_heritages(
    request: HeritageImportRequest,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        data = import_heritages(request.items, dry_run=request.dry_run)
        msg = "校验完成" if request.dry_run else "导入完成"
        return {"code": 200, "msg": msg, "data": data}
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] import 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "批量导入失败，请检查数据或 Neo4j", "data": None}


@admin_router.put("/heritages/{heritage_id}", summary="修改世界遗产")
def admin_update_heritage(
    heritage_id: str,
    request: HeritageWriteRequest,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        data = update_heritage(heritage_id, request.model_dump())
        return {"code": 200, "msg": "修改成功", "data": data}
    except HeritageNotFound as exc:
        return {"code": 404, "msg": str(exc), "data": None}
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] update 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "修改遗产失败，请检查数据或 Neo4j", "data": None}


@admin_router.delete("/heritages/{heritage_id}", summary="移入回收站")
def admin_delete_heritage(
    heritage_id: str,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        delete_heritage(heritage_id)
        return {
            "code": 200,
            "msg": "已移入回收站，可在回收站恢复",
            "data": {"id": heritage_id},
        }
    except HeritageNotFound as exc:
        return {"code": 404, "msg": str(exc), "data": None}
    except HeritageConflict as exc:
        return {"code": 409, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] delete 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "删除遗产失败，请检查 Neo4j", "data": None}


@admin_router.get("/trash", summary="回收站列表")
def admin_trash_list(current_admin: dict = Depends(get_current_admin)):
    try:
        return {"code": 200, "msg": "查询成功", "data": list_trash()}
    except Exception as exc:
        print(f"[admin] trash 查询失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "查询回收站失败，请检查 Neo4j", "data": None}


@admin_router.delete("/trash", summary="清空回收站")
def admin_empty_trash(current_admin: dict = Depends(get_current_admin)):
    try:
        count = empty_trash()
        return {
            "code": 200,
            "msg": f"回收站已清空，共彻底删除 {count} 条",
            "data": {"deleted": count},
        }
    except Exception as exc:
        print(f"[admin] empty trash 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "清空回收站失败，请检查 Neo4j", "data": None}


@admin_router.post("/trash/{heritage_id}/restore", summary="从回收站恢复遗产")
def admin_restore_heritage(
    heritage_id: str,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        data = restore_heritage(heritage_id)
        return {"code": 200, "msg": "已恢复到正式图谱", "data": data}
    except HeritageNotFound as exc:
        return {"code": 404, "msg": str(exc), "data": None}
    except HeritageConflict as exc:
        return {"code": 409, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] restore 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "恢复遗产失败，请检查 Neo4j", "data": None}


@admin_router.delete("/trash/{heritage_id}", summary="彻底删除回收站中的遗产")
def admin_purge_heritage(
    heritage_id: str,
    current_admin: dict = Depends(get_current_admin),
):
    try:
        purge_heritage(heritage_id)
        return {"code": 200, "msg": "已彻底删除", "data": {"id": heritage_id}}
    except HeritageNotFound as exc:
        return {"code": 404, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[admin] purge 失败：{type(exc).__name__}: {str(exc)[:200]}")
        return {"code": 500, "msg": "彻底删除失败，请检查 Neo4j", "data": None}
