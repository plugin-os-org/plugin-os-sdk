from abc import ABC
from dataclasses import dataclass, asdict

class LogExtra(ABC):
    """
    插件日志扩展字段基类，要求子类使用 @dataclass 修饰。
    宿主侧（StdoutLogger）会拦截并过滤其中的敏感字段（如 token, password）。
    """
    def to_dict(self) -> dict:
        if hasattr(self, "__dataclass_fields__"):
            return asdict(self)
        raise TypeError("LogExtra subclass must be a @dataclass.")