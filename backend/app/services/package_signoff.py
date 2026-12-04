"""巡查方案包签领单领域服务：领用受理、出发确认与实签凭据留存。

业务约束：
- 只允许把已获准的路段作为执行依据，撤销的路段不得出发；
- 一个巡查时段只保留一项有效派发，时段冲突时明确返回已有资格的班组；
- 已签领的单据保留当时采用的文件和路段，后续生成新包不改原签领。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.services.patrol_package import _append_row, next_code
from app.store import store


class PackageSignoffService(BaseModuleService):
    MODULE = "package_signoff"
    ENTITY = "巡查方案包签领单"
    OPERATION_TERM = "出发确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["单号", "包编号", "关联方案", "班组", "巡查时段", "签领路段", "采用文件", "签领时间", "备注说明"]
    REQUIRED_FIELDS = ["单号", "包编号", "班组", "巡查时段"]
    STATUS_ORDER = ["领用受理", "已出发", "已作废"]
    ACTION_RULES = {"作废签领": "已作废"}
    NEGATIVE_ACTIONS = ["作废签领"]

    def depart(self, sheet_id: int, segment_code: str) -> tuple[dict[str, Any] | None, str]:
        """出发确认：把签领单上已获准的路段办成本时段的真实派发。"""
        sheet = store.find(self.MODULE, sheet_id)
        if sheet is None:
            return None, f"巡查方案包签领单 {sheet_id} 不存在或已归档"
        if sheet.get("status") != "领用受理":
            return None, f"签领单{sheet['单号']}当前状态为{sheet.get('status')}，不能办理出发确认"
        segment_code = (segment_code or "").strip()
        segment = next(
            (s for s in store.rows("route_segment") if s.get("分段编号") == segment_code), None
        )
        if segment is None:
            return None, f"路线分段 {segment_code or '（空）'} 不存在"
        claimed = str(sheet.get("签领路段", ""))
        if segment_code not in claimed:
            return None, (
                f"分段{segment_code}不在签领单{sheet['单号']}的签领路段（{claimed}）内，"
                "不能作为执行依据"
            )
        if segment.get("status") != "已获准":
            return None, (
                f"分段{segment_code}（{segment['道路名称']}）通行资格已撤销，撤销的路段不得出发"
            )
        slot = sheet.get("巡查时段", "")
        holder = next(
            (
                d for d in store.rows("dispatch_record")
                if d.get("巡查时段") == slot and d.get("status") == "有效"
            ),
            None,
        )
        if holder is not None:
            return None, (
                f"巡查时段「{slot}」已有有效派发：{holder['班组']}"
                f"（{holder['道路名称']} {holder['分段编号']}），一个时段只保留一项有效派发；"
                f"{segment['道路名称']}当前有资格出发的班组为{holder['班组']}"
            )
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        dispatch = {
            "派发编号": next_code("dispatch_record", "派发编号", "DP-"),
            "巡查时段": slot,
            "班组": sheet["班组"],
            "道路名称": segment["道路名称"],
            "分段编号": segment["分段编号"],
            "签领单号": sheet["单号"],
            "包编号": sheet["包编号"],
            "派发时间": now,
            "备注说明": "巡查方案包签领单办理的真实派发",
            "status": "有效",
            "pending": False,
            "abnormal": False,
        }
        _append_row("dispatch_record", dispatch)
        with store.edit(self.MODULE):
            current = store.find(self.MODULE, sheet_id)
            if current is not None:
                current["status"] = "已出发"
                current["pending"] = False
                current["出发道路"] = segment["道路名称"]
                current["出发分段"] = segment["分段编号"]
                current["派发编号"] = dispatch["派发编号"]
                current["出发时间"] = now
        with store.edit("patrol_package"):
            package = next(
                (p for p in store.rows("patrol_package") if p.get("包编号") == sheet["包编号"]),
                None,
            )
            if package is not None:
                package["status"] = "已派发"
                package["pending"] = False
        message = (
            f"签领单{sheet['单号']}出发确认完成：{sheet['班组']}沿{segment['道路名称']}"
            f"（{segment['分段编号']}）于{slot}出发，派发编号{dispatch['派发编号']}"
        )
        return dispatch, message
