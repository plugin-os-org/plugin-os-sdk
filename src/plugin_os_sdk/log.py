"""
@file: src/plugin_os_sdk/log.py
@brief: 定义了 SDK 的日志扩展字段基类.
@details:
- LogExtra: 插件日志扩展字段基类，要求子类使用 @dataclass 修饰。宿主侧（StdoutLogger）会拦截并过滤其中的敏感字段（如 token, password）。
"""

from abc import ABC
from dataclasses import asdict, is_dataclass
from typing import Any


class LogExtra(ABC):
    """
    插件日志扩展字段基类，要求子类使用 @dataclass 修饰。宿主侧（StdoutLogger）会拦截并过滤其中的敏感字段（如 token, password）。

    Functions:
        to_dict: 将 dataclass 转换为字典.
    """

    def to_dict(self) -> dict[str, Any]:
        """将 dataclass 转换为字典.

        Returns:
            dict[str, Any]: 字典表示的 dataclass 对象

        Raises:
            TypeError: 如果子类没有使用 @dataclass 修饰，则抛出 TypeError 异常。
        """

        if is_dataclass(self):
            result: dict[str, Any] = asdict(self)
            return result

        raise TypeError("LogExtra subclass must be a @dataclass.")
