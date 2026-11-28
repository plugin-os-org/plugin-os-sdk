"""插件日志扩展和本地日志工具。

``LogExtra`` 提供基于 dataclass 的结构化字段；``TuiLocalLogger`` 将记录保存到有界内存队列
和独立日志文件中，不会将常规记录写入终端。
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
    """结构化日志字段的基类。

    子类必须使用 dataclass 装饰，才能转换为字典。
    """

    def to_dict(self) -> dict[str, Any]:
        """将 dataclass 字段转换为字典。

        Returns:
            包含 dataclass 字段和值的字典。

        Raises:
            TypeError: 子类未使用 dataclass 装饰时引发。
        """

        if is_dataclass(self):
            result: dict[str, Any] = asdict(self)
            return result
        raise TypeError("LogExtra subclass must be a @dataclass.")


class TuiLocalLogger(LoggerFacade):
    """为 TUI 插件提供文件和内存日志记录。

    Args:
        plugin_id: 用于区分此插件日志记录的标识符。
        max_queue_size: 内存中保留的最大记录数，默认为 1000。

    Attributes:
        plugin_id: 使用此日志器的插件标识符。
        _queue: 有界内存日志记录队列。
        _lock: 用于同步队列访问的锁。
        _log_file: 用于持久化日志记录的文件。

    日志器通过 :meth:`pop_logs` 向 UI 提供记录，并将记录持久化到插件专属文件中。
    """

    def __init__(self, plugin_id: str, max_queue_size: int = 1000) -> None:
        """初始化本地日志器及其记录队列。

        Args:
            plugin_id: 用于区分此插件日志记录的标识符。
            max_queue_size: 内存中保留的最大记录数。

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
        """创建日志记录，将其加入队列并追加到日志文件。

        Args:
            level: 以大写形式保存的日志级别。
            message: 便于阅读的日志消息。
            extra: 结构化日志字段或普通字典。

        Returns:
            无返回值。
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
        """记录调试级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        self._log("DEBUG", message, extra)

    def info(
        self, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录信息级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        self._log("INFO", message, extra)

    def warning(
        self, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录警告级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        self._log("WARNING", message, extra)

    def error(
        self, message: str, extra: LogExtra | dict[str, Any] | None = None
    ) -> None:
        """记录错误级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        self._log("ERROR", message, extra)

    def pop_logs(self) -> list[dict[str, Any]]:
        """返回并清空当前内存队列中的所有日志记录。

        Returns:
            按插入顺序排列的日志记录。
        """
        with self._lock:
            logs = list(self._queue)
            self._queue.clear()
            return logs
