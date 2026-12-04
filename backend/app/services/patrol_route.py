"""巡查路线领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

发布方案时改用巡查方案包签领单办理真实派发：记录本时段确实出发的班组和道路，
只允许把已获准的路段作为执行依据；没有方案包的路线维持原发布流程。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class PatrolRouteService(BaseModuleService):
    MODULE = "patrol_route"
    ENTITY = "巡查方案"
    OPERATION_TERM = "发布方案"
    ACTION_HOLD = None
    LIST_FIELDS = ["路线名称", "途经隐患点", "巡查周期", "巡查内容", "负责人", "最近巡查", "下次巡查", "备注说明"]
    REQUIRED_FIELDS = ["路线名称", "途经隐患点", "巡查周期"]
    STATUS_ORDER = ["待执行", "已执行", "正常", "发现异常", "需加密"]
    ACTION_RULES = {"发布方案": "已执行", "记录正常": "正常", "标记异常": "发现异常", "加密巡查": "需加密"}
    NEGATIVE_ACTIONS = []

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action != "发布方案":
            return super()._run_action(entry_id, action)
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        hp_id = entry.get("途经隐患点", "")
        plan_names = {
            p.get("方案名称")
            for p in store.rows("emergency_plan")
            if p.get("关联隐患点") == hp_id
        }
        packages = [p for p in store.rows("patrol_package") if p.get("关联方案") in plan_names]
        if not packages:
            # 没有巡查方案包的路线不涉及外业签领，维持原发布流程
            return super()._run_action(entry_id, action)
        package_codes = {p.get("包编号") for p in packages}
        dispatches = [
            d for d in store.rows("dispatch_record")
            if d.get("包编号") in package_codes and d.get("status") == "有效"
        ]
        if not dispatches:
            return None, (
                "本时段尚无有效派发：需先由外业队下载巡查方案包并完成出发确认，"
                "只允许把已获准的路段作为执行依据"
            )
        dispatch = dispatches[-1]
        entry["出发班组"] = dispatch["班组"]
        entry["出发道路"] = dispatch["道路名称"]
        entry["关联签领单"] = dispatch["签领单号"]
        note = (
            f"{dispatch['巡查时段']}由{dispatch['班组']}沿{dispatch['道路名称']}"
            f"（{dispatch['分段编号']}）出发，签领单{dispatch['签领单号']}"
        )
        remark = str(entry.get("备注说明") or "")
        entry["备注说明"] = f"{remark}；{note}" if remark else note
        entry["status"] = "已执行"
        entry["pending"] = False
        entry["abnormal"] = False
        return entry, (
            f"巡查方案已发布：本时段由{dispatch['班组']}沿{dispatch['道路名称']}"
            f"（{dispatch['分段编号']}）出发，签领单{dispatch['签领单号']}"
        )
