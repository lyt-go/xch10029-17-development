"""派发记录领域服务：巡查时段内的真实派发，一个时段只保留一项有效派发。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DispatchRecordService(BaseModuleService):
    MODULE = "dispatch_record"
    ENTITY = "派发记录"
    OPERATION_TERM = "取消派发"
    ACTION_HOLD = None
    LIST_FIELDS = ["派发编号", "巡查时段", "班组", "道路名称", "分段编号", "签领单号", "包编号", "派发时间", "备注说明"]
    REQUIRED_FIELDS = ["派发编号", "巡查时段", "班组", "道路名称"]
    STATUS_ORDER = ["有效", "已取消"]
    ACTION_RULES = {"取消派发": "已取消"}
    NEGATIVE_ACTIONS = ["取消派发"]
