from abc import ABC
from dataclasses import asdict
from typing import Any


class LogExtra(ABC):
    """
    插件日志扩展字段基类，要求子类使用 @dataclass 修饰。
    宿主侧（StdoutLogger）会拦截并过滤其中的敏感字段（如 token, password）。
    """

    def to_dict(self) -> dict[str, Any]:
        if hasattr(self, "__dataclass_fields__"):
            return asdict(self)  # type: ignore # TODO: 解决asdict在mypy strict 上的问题
        raise TypeError("LogExtra subclass must be a @dataclass.")
