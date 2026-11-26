"""
@file: src/plugin_os_sdk/log.py
@brief: 定义了 SDK 的日志扩展字段基类以及 TUI 专属本地日志。
@details:
- LogExtra: 插件日志扩展字段基类，要求子类使用 @dataclass 修饰。
- TuiLocalLogger: 供 TUI 插件使用的本地日志实现，不污染终端，支持内存队列拉取。
"""

import datetime
import json
import sys
import threading
from abc import ABC
from collections import deque
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from .ctx import LoggerFacade


class LogExtra(ABC):
    """插件日志扩展字段基类，要求子类使用 @dataclass 修饰。

    Functions:
        to_dict: 将 dataclass 转换为字典。
    """

    def to_dict(self) -> dict[str, Any]:
        """将 dataclass 转换为字典.

        Returns:
            dict[str, Any]: dataclass 转换后的字典表示。

        Raises:
            TypeError: 如果子类未使用 @dataclass 修饰，则抛出异常
        """

        if is_dataclass(self):
            result: dict[str, Any] = asdict(self)
            return result
        raise TypeError("LogExtra subclass must be a @dataclass.")


class TuiLocalLogger(LoggerFacade):
    """专供 TUI 插件使用的日志实现。不写入 stdout/stderr，而是写入内存环形队列和独立的文件，供 UI 组件轮询拉取。

    Args:
        plugin_id (str): 插件 ID，用于区分不同插件的日志。
        max_queue_size (int, optional): 内存队列的最大容量。Defaults to 1000.

    Attributes:
        plugin_id (str): 插件 ID，用于区分不同插件的日志。
        _queue (deque): 内存队列，用于存储日志记录。
        _log_file (Path): 日志文件路径。

    Functions:
        debug: 记录调试级别日志。
        info: 记录信息级别日志。
        warning: 记录警告级别日志。
        error: 记录错误级别日志。
        pop_logs: 取出并清空当前的日志缓存，供 TUI 框架通过定时器拉取渲染。
    """

    def __init__(self, plugin_id: str, max_queue_size: int = 1000) -> None:
        """初始化 TuiLocalLogger 实例。

        Args:
            plugin_id (str): 插件 ID，用于区分不同插件的日志。
            max_queue_size (int, optional): 内存队列的最大容量。Defaults to 1000.
        """
        self.plugin_id = plugin_id
        self._queue: deque[dict[str, Any]] = deque(maxlen=max_queue_size)
        self._lock = threading.Lock()

        # 将日志独立落盘，防止 TUI 崩溃丢失信息
        log_dir = Path("logs")
        try:
            log_dir.mkdir(exist_ok=True)
            self._log_file = log_dir / f"{plugin_id}.log"
        except OSError as e:
            # 如果连目录都无法创建，降级到当前目录
            sys.stderr.write(f"[TuiLocalLogger] Failed to create log dir: {e}\n")
            self._log_file = Path(f"{plugin_id}_fallback.log")

    def _log(
        self, level: str, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录日志。

        Args:
            level (str): 日志级别。
            message (str): 日志消息。
            extra (LogExtra | dict[str, Any] | None, optional): 额外日志信息。Defaults to None.
        """
        record: dict[str, Any] = {
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "level": level.upper(),
            "message": message,
            "extra": extra.to_dict() if isinstance(extra, LogExtra) else extra,
        }

        # 1. 写入内存队列供 UI 消费
        with self._lock:
            self._queue.append(record)

        # 2. 写入独立文件供事后审计
        try:
            with open(self._log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as e:
            # 降级处理：日志文件写入失败不应阻断业务流程，但必须记录下来。
            # 1. 向内存队列注入一条降级错误提示，确保 UI 能够展示。
            error_record: dict[str, Any] = {
                "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "level": "ERROR",
                "message": f"日志文件写入失败 (降级至内存): {e}",
                "extra": None,
            }
            with self._lock:
                self._queue.append(error_record)

            # 2. 输出到 stderr 作为最后一道防线（Textual 退出时能看到）
            sys.stderr.write(
                f"[TuiLocalLogger] Failed to write to '{self._log_file}': {e}\n"
            )
            sys.stderr.flush()

    def debug(
        self, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录调试级别日志。

        Args:
            message (str): 日志消息。
            extra (LogExtra | dict[str, Any] | None, optional): 额外日志信息。Defaults to None.
        """
        self._log("DEBUG", message, extra)

    def info(
        self, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录信息级别日志。

        Args:
            message (str): 日志消息。
            extra (LogExtra | dict[str, Any] | None, optional): 额外日志信息。Defaults to None.
        """
        self._log("INFO", message, extra)

    def warning(
        self, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录警告级别日志。

        Args:
            message (str): 日志消息。
            extra (LogExtra | dict[str, Any] | None, optional): 额外日志信息。Defaults to None.
        """
        self._log("WARNING", message, extra)

    def error(
        self, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录错误级别日志。

        Args:
            message (str): 日志消息。
            extra (LogExtra | dict[str, Any] | None, optional): 额外日志信息。Defaults to None.
        """
        self._log("ERROR", message, extra)

    def pop_logs(self) -> list[dict[str, Any]]:
        """取出并清空当前的日志缓存，供 TUI 框架通过定时器拉取渲染。

        Returns:
            list[dict[str, Any]]: 当前缓存的日志记录列表。
        """
        with self._lock:
            logs = list(self._queue)
            self._queue.clear()
            return logs
