"""路线分段领域服务：应急方案行车路线的分段台账，调度席维护各路段的通行资格。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RouteSegmentService(BaseModuleService):
    MODULE = "route_segment"
    ENTITY = "路线分段"
    OPERATION_TERM = "撤销通行资格"
    ACTION_HOLD = None
    LIST_FIELDS = ["分段编号", "关联方案", "关联隐患点", "道路名称", "路段区间", "通行说明", "备注说明"]
    REQUIRED_FIELDS = ["分段编号", "关联方案", "道路名称"]
    STATUS_ORDER = ["已获准", "已撤销"]
    ACTION_RULES = {"撤销通行资格": "已撤销", "恢复通行资格": "已获准"}
    NEGATIVE_ACTIONS = ["撤销通行资格"]
