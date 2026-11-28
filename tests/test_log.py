"""测试结构化日志字段和 TUI 本地日志器。

测试覆盖 dataclass 转换、内存队列行为、文件输出，以及文件系统操作失败时的降级处理。
"""

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from plugin_os_sdk.log import LogExtra, TuiLocalLogger


@dataclass
class ExampleLogExtra(LogExtra):
    """为结构化日志测试提供 dataclass 字段。

    此测试模型用于确认结构化字段可正确转换和序列化，且不会丢失值。

    ``request_id`` 和 ``retry`` 字段分别提供字符串和整数值。
    """

    request_id: str
    retry: int


class NonDataclassLogExtra(LogExtra):
    """为错误路径测试提供一个非 dataclass 实现。

    Notes:
        此类特意不使用 dataclass 装饰，以触发 ``to_dict`` 的错误路径。
    """


def test_log_extra_converts_dataclass_to_dict() -> None:
    """验证 dataclass 转换会保留所有字段和值。

    Returns:
        无返回值。
    """
    # 准备包含不同类型字段的扩展对象，确保转换不遗漏字段。
    extra = ExampleLogExtra(request_id="req-123", retry=2)

    # 转换结果应是普通字典，且字段和值与对象一致。
    assert extra.to_dict() == {"request_id": "req-123", "retry": 2}


def test_log_extra_requires_dataclass() -> None:
    """验证 ``to_dict`` 会拒绝非 dataclass 子类。

    Returns:
        无返回值。
    """
    # 该子类未使用 dataclass，转换操作必须拒绝而不能返回空结果。
    with pytest.raises(TypeError, match="must be a @dataclass"):
        NonDataclassLogExtra().to_dict()


def test_tui_logger_writes_levels_to_queue_and_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证所有日志级别都会写入内存和 JSON Lines 文件。

    Args:
        monkeypatch: 将工作目录切换到隔离的临时目录。

    Returns:
        无返回值。
    """
    # 日志器使用相对路径写文件，因此先记录并在测试结束前恢复原目录。
    original_cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as temp_dir:
        tmp_path = Path(temp_dir)
        monkeypatch.chdir(tmp_path)
        logger = TuiLocalLogger("image_resizer")
        extra = ExampleLogExtra(request_id="请求-123", retry=1)

        # 依次覆盖各日志方法和两种额外字段输入形式。
        logger.debug("debug message")
        logger.info("info message", extra=extra)
        logger.warning("warning message", extra={"source": "test"})
        logger.error("error message")

        # 队列记录应保留级别、额外字段和时间戳。
        records = logger.pop_logs()
        assert [record["level"] for record in records] == [
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
        ]
        assert records[1]["extra"] == {"request_id": "请求-123", "retry": 1}
        assert records[2]["extra"] == {"source": "test"}
        assert all(record["timestamp"] for record in records)

        # 磁盘记录应为与内存队列相同的 JSON Lines 内容。
        file_records = [
            json.loads(line)
            for line in (tmp_path / "logs" / "image_resizer.log")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        assert file_records == records
        monkeypatch.chdir(original_cwd)


def test_tui_logger_queue_is_bounded_and_pop_clears(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证有界队列会保留最近记录，并在读取时清空。

    Args:
        monkeypatch: 将工作目录切换到隔离的临时目录。

    Returns:
        无返回值。
    """
    # 使用容量为 2 的队列写入 3 条记录，验证环形队列保留最新两条。
    original_cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as temp_dir:
        monkeypatch.chdir(Path(temp_dir))
        logger = TuiLocalLogger("bounded", max_queue_size=2)

        logger.info("first")
        logger.info("second")
        logger.info("third")

        assert [record["message"] for record in logger.pop_logs()] == [
            "second",
            "third",
        ]
        assert logger.pop_logs() == []
        monkeypatch.chdir(original_cwd)


def test_tui_logger_falls_back_when_log_directory_cannot_be_created(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """验证目录创建失败时会回退到本地日志文件。

    Args:
        monkeypatch: 隔离工作目录并模拟 mkdir 失败。
        capsys: 捕获初始化时写入 stderr 的警告。

    Returns:
        无返回值。
    """
    # 记录当前目录，避免临时目录退出时工作目录仍指向已删除路径。
    original_cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as temp_dir:
        monkeypatch.chdir(Path(temp_dir))

        def fail_mkdir(self: Path, *args: Any, **kwargs: Any) -> None:
            """不创建日志目录，而是引发 I/O 错误。

            Args:
                self: 接收 ``mkdir`` 调用的 Path 实例。
                *args: 传递给 ``Path.mkdir`` 的位置参数。
                **kwargs: 传递给 ``Path.mkdir`` 的关键字参数。

            Raises:
                OSError: 始终引发，用于模拟文件系统故障。

            Returns:
                无返回值。
            """
            raise OSError("directory unavailable")

        # 仅在构造日志器期间替换 mkdir，避免影响后续文件操作。
        with monkeypatch.context() as patch:
            patch.setattr(Path, "mkdir", fail_mkdir)
            logger = TuiLocalLogger("fallback")

        assert (
            "Failed to create log dir: directory unavailable" in capsys.readouterr().err
        )

        # 写入后验证 fallback 路径被采用，而不是预期的 logs 子目录路径。
        logger.info("kept in fallback")
        fallback_path = Path("fallback_fallback.log")
        assert fallback_path.is_file()
        assert not (Path("logs") / "fallback.log").exists()
        assert (
            json.loads(fallback_path.read_text(encoding="utf-8"))["message"]
            == "kept in fallback"
        )
        monkeypatch.chdir(original_cwd)


def test_tui_logger_reports_file_write_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """验证写入失败时内存中的记录仍会保留，且错误会被报告。

    Args:
        monkeypatch: 隔离工作目录并模拟 open 失败。
        capsys: 捕获写入失败时发送到 stderr 的消息。

    Returns:
        无返回值。
    """
    # 使用独立目录，避免本测试与其他日志文件相互影响。
    original_cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as temp_dir:
        monkeypatch.chdir(Path(temp_dir))
        logger = TuiLocalLogger("write_failure")

        def fail_open(*args: Any, **kwargs: Any) -> Any:
            """不打开日志文件，而是引发 I/O 错误。

            Args:
                *args: 传递给 ``open`` 的位置参数。
                **kwargs: 传递给 ``open`` 的关键字参数。

            Raises:
                OSError: 始终引发，用于模拟文件系统故障。

            Returns:
                无返回值。
            """
            raise OSError("disk unavailable")

        # 仅在日志调用期间替换 open，保留其余测试环境的文件操作能力。
        with monkeypatch.context() as patch:
            patch.setattr("builtins.open", fail_open)
            logger.error("important event")

        # 原始记录和降级提示都应进入内存队列，错误详情也应输出到 stderr。
        records = logger.pop_logs()
        assert records[0]["message"] == "important event"
        assert records[1]["level"] == "ERROR"
        assert (
            records[1]["message"] == "日志文件写入失败 (降级至内存): disk unavailable"
        )
        assert "Failed to write to" in capsys.readouterr().err
        monkeypatch.chdir(original_cwd)
