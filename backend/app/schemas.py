"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


class SegmentExportPayload(BaseModel):
    """应急方案导出路线分段的请求：可指定巡查时段、生成人和待核说明。"""

    巡查时段: str | None = None
    生成人: str | None = None
    文件说明: str | None = None


class PackageDownloadPayload(BaseModel):
    """外业队下载巡查方案包的请求：按班组受理可用路段签领。"""

    班组: str = ""


class DepartPayload(BaseModel):
    """签领单出发确认的请求：指定本次出发的路线分段。"""

    分段编号: str = ""
