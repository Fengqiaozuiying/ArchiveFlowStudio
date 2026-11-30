import uuid
from dataclasses import dataclass, field
from typing import List

DEFAULT_GROUP_ID = "default"

# 组内任务一次性排序规则
SORT_MODE_NAME = "name"
SORT_MODE_CREATED = "created"
SORT_MODE_STATUS = "status"
SORT_MODES = (SORT_MODE_NAME, SORT_MODE_CREATED, SORT_MODE_STATUS)


def new_group_id() -> str:
    return "g_" + str(uuid.uuid4())[:8]


@dataclass
class TaskGroup:
    group_id: str = DEFAULT_GROUP_ID
    name: str = "默认组"
    collapsed: bool = False
    task_order: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "group_id": self.group_id,
            "name": self.name,
            "collapsed": self.collapsed,
            "task_order": list(self.task_order),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TaskGroup":
        return cls(
            group_id=data.get("group_id", DEFAULT_GROUP_ID),
            name=data.get("name", "默认组"),
            collapsed=bool(data.get("collapsed", False)),
            task_order=list(data.get("task_order", [])),
        )
