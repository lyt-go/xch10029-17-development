"""巡查方案包领域服务：由应急方案导出路线分段生成外业方案包，供外业队下载签领。

业务约束：
- 只把本方案的路线分段放进包里，邻点同名道路关联的是别的方案，不得进入本包；
- 签领时只受理已获准的路段，下载成功本身不代表所有路段已经签领；
- 文件可回读待核说明与各路段的通行资格、签领状态，供巡查工作台核对。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

DEFAULT_SLOT = "08:00-12:00"
DEFAULT_NOTE = (
    "待核说明：本包路段以签领时通行资格为准，已签领路段以巡查方案包签领单为准；"
    "回读文件仅供巡查工作台核对，下载成功不代表所有路段已经签领。"
)


def next_code(module: str, field: str, prefix: str) -> str:
    """按既有编号的最大序号生成下一个业务编号（如 PK-718、QL-321、DP-106）。"""
    numbers: list[int] = []
    for row in store.rows(module):
        code = str(row.get(field, ""))
        if code.startswith(prefix):
            try:
                numbers.append(int(code[len(prefix):]))
            except ValueError:
                continue
    return f"{prefix}{(max(numbers) if numbers else 0) + 1}"


def _append_row(module: str, row: dict[str, Any]) -> dict[str, Any]:
    with store.edit(module):
        rows = store.rows(module)
        row["id"] = max((int(r.get("id", 0)) for r in rows), default=0) + 1
        rows.append(row)
    return row


class PatrolPackageService(BaseModuleService):
    MODULE = "patrol_package"
    ENTITY = "巡查方案包"
    OPERATION_TERM = "下载签领"
    ACTION_HOLD = None
    LIST_FIELDS = ["包编号", "关联方案", "关联隐患点", "巡查时段", "包含路段", "文件说明", "生成人", "生成日期", "备注说明"]
    REQUIRED_FIELDS = ["包编号", "关联方案", "巡查时段"]
    STATUS_ORDER = ["已生成", "已签领", "已派发"]
    ACTION_RULES: dict[str, str] = {}
    NEGATIVE_ACTIONS: list[str] = []

    def generate_for_plan(
        self,
        plan_id: int,
        slot: str | None = None,
        operator: str | None = None,
        note: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """导出路线分段：由应急方案生成一份新的巡查方案包。

        重新生成只会产生新包，不会改动既有签领单当时采用的文件和路段。
        """
        plan = store.find("emergency_plan", plan_id)
        if plan is None:
            return None, f"应急预案 {plan_id} 不存在或已归档"
        plan_name = plan.get("方案名称", "")
        # 只取本方案的路段；邻点同名道路关联的是别的方案，不会进入本包
        segments = [s for s in store.rows("route_segment") if s.get("关联方案") == plan_name]
        if not segments:
            return None, f"应急方案「{plan_name}」没有可导出的路线分段"
        segment_text = "、".join(
            f"{s['分段编号']}{s['道路名称']}（{s.get('status', '')}）" for s in segments
        )
        today = datetime.now().strftime("%Y-%m-%d")
        package = {
            "包编号": next_code(self.MODULE, "包编号", "PK-"),
            "关联方案": plan_name,
            "关联隐患点": plan.get("关联隐患点", ""),
            "巡查时段": (slot or "").strip() or f"{today} {DEFAULT_SLOT}",
            "包含路段": segment_text,
            "文件说明": (note or "").strip() or DEFAULT_NOTE,
            "生成人": (operator or "").strip() or "调度席",
            "生成日期": today,
            "备注说明": f"由应急方案「{plan_name}」导出的外业巡查方案包",
            "status": "已生成",
            "pending": True,
            "abnormal": False,
        }
        _append_row(self.MODULE, package)
        return package, f"已导出路线分段并生成巡查方案包{package['包编号']}：{segment_text}"

    def download(self, package_id: int, team: str) -> tuple[dict[str, Any] | None, str]:
        """外业队下载方案包：按当前已获准的可用路段受理签领，生成签领单。

        签领单快照当时采用的文件和路段；下载成功不代表所有路段已经签领。
        """
        package = store.find(self.MODULE, package_id)
        if package is None:
            return None, f"巡查方案包 {package_id} 不存在或已归档"
        team = (team or "").strip()
        if not team:
            return None, "缺少签领班组，无法受理下载签领"
        segments = [
            s for s in store.rows("route_segment")
            if s.get("关联方案") == package.get("关联方案")
        ]
        available = [s for s in segments if s.get("status") == "已获准"]
        if not available:
            return None, f"方案包{package['包编号']}当前没有已获准的可用路段，无法受理签领"
        claimed = "、".join(f"{s['分段编号']}{s['道路名称']}" for s in available)
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        sheet = {
            "单号": next_code("package_signoff", "单号", "QL-"),
            "包编号": package["包编号"],
            "关联方案": package["关联方案"],
            "班组": team,
            "巡查时段": package["巡查时段"],
            "签领路段": claimed,
            "采用文件": f"{package['包编号']}路线分段文件（{package['生成日期']}生成）",
            "签领时间": now,
            "备注说明": "下载受理的可用路段签领，尚未确认出发",
            "status": "领用受理",
            "pending": True,
            "abnormal": False,
        }
        _append_row("package_signoff", sheet)
        if package.get("status") == "已生成":
            with store.edit(self.MODULE):
                current = store.find(self.MODULE, package_id)
                if current is not None and current.get("status") == "已生成":
                    current["status"] = "已签领"
        message = (
            f"方案包{package['包编号']}下载成功，{team}已受理{len(available)}个可用路段签领"
            f"（{claimed}），签领单{sheet['单号']}；下载成功不代表所有路段已经签领，以签领单为准"
        )
        return sheet, message

    def file_content(self, package_id: int) -> tuple[dict[str, Any] | None, str]:
        """回读方案包文件：待核说明 + 各路段通行资格与签领状态。"""
        package = store.find(self.MODULE, package_id)
        if package is None:
            return None, f"巡查方案包 {package_id} 不存在或已归档"
        segments = [
            s for s in store.rows("route_segment")
            if s.get("关联方案") == package.get("关联方案")
        ]
        sheets = [
            s for s in store.rows("package_signoff")
            if s.get("包编号") == package.get("包编号") and s.get("status") != "已作废"
        ]
        lines = [
            f"巡查方案包{package['包编号']}（路线分段文件）",
            f"关联方案：{package['关联方案']}",
            f"关联隐患点：{package['关联隐患点']}",
            f"巡查时段：{package['巡查时段']}",
            f"生成人：{package['生成人']}　生成日期：{package['生成日期']}",
            f"文件说明：{package['文件说明']}",
            "路段明细：",
        ]
        for seg in segments:
            holders = [s for s in sheets if seg["分段编号"] in str(s.get("签领路段", ""))]
            if holders:
                detail = "；".join(
                    f"{h['班组']}（{h['单号']}，{h['status']}）" for h in holders
                )
                sign_status = f"已签领：{detail}"
            else:
                sign_status = "未签领"
            lines.append(
                f"- {seg['分段编号']} {seg['道路名称']}｜通行资格：{seg.get('status', '')}｜签领状态：{sign_status}"
            )
        lines.append("说明：下载成功不代表所有路段已经签领，已签领路段以巡查方案包签领单为准。")
        return {"package": package, "content": "\n".join(lines)}, "文件回读成功"
