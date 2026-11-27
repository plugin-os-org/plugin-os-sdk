"""
@file tests/test_log.py
@brief: 使用 pytest 框架测试日志扩展字段和 TUI 本地日志。
@details:
- test_log_extra_converts_dataclass_to_dict: 测试 dataclass 日志扩展字段的转换。
- test_log_extra_requires_dataclass: 测试非 dataclass 扩展字段的拒绝行为。
- test_tui_logger_writes_levels_to_queue_and_file: 测试各级日志写入队列和文件。
- test_tui_logger_queue_is_bounded_and_pop_clears: 测试日志队列容量限制和清空行为。
- test_tui_logger_falls_back_when_log_directory_cannot_be_created: 测试日志目录创建失败时的降级。
- test_tui_logger_reports_file_write_failure: 测试日志文件写入失败时保留内存日志并报告错误。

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
    """测试用日志扩展字段。

    用于验证 dataclass 扩展字段可转换为普通字典，并能被日志记录序列化。

    Attributes:
        request_id (str): 请求标识。
        retry (int): 当前重试次数。
    """

    request_id: str
    retry: int


class NonDataclassLogExtra(LogExtra):
    """用于验证未使用 dataclass 时 LogExtra.to_dict 会报错的测试类。

    Notes:
        该类有意不使用 @dataclass，以覆盖 to_dict 的错误分支。
    """


def test_log_extra_converts_dataclass_to_dict() -> None:
    """验证 dataclass 扩展字段转换后的字典保留全部字段和值。"""
    # 准备包含不同类型字段的扩展对象，确保转换不遗漏字段。
    extra = ExampleLogExtra(request_id="req-123", retry=2)

    # 转换结果应是普通字典，且字段和值与对象一致。
    assert extra.to_dict() == {"request_id": "req-123", "retry": 2}


def test_log_extra_requires_dataclass() -> None:
    """验证普通 LogExtra 子类调用 to_dict 时明确报错。"""
    # 该子类未使用 dataclass，转换操作必须拒绝而不能返回空结果。
    with pytest.raises(TypeError, match="must be a @dataclass"):
        NonDataclassLogExtra().to_dict()


def test_tui_logger_writes_levels_to_queue_and_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证四种日志级别同时写入内存队列和 JSON Lines 文件。

    Args:
        monkeypatch (pytest.MonkeyPatch): 将工作目录临时切换到隔离目录。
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
    """验证队列达到上限后淘汰旧记录，读取后清空队列。

    Args:
        monkeypatch (pytest.MonkeyPatch): 将日志文件写入限制在隔离目录。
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
    """验证日志目录创建失败后使用 fallback 文件继续记录日志。

    Args:
        monkeypatch (pytest.MonkeyPatch): 隔离工作目录并模拟目录创建失败。
        capsys (pytest.CaptureFixture[str]): 捕获初始化失败时的 stderr 提示。
    """
    # 记录当前目录，避免临时目录退出时工作目录仍指向已删除路径。
    original_cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as temp_dir:
        monkeypatch.chdir(Path(temp_dir))

        def fail_mkdir(self: Path, *args: Any, **kwargs: Any) -> None:
            """模拟日志目录创建失败。

            Args:
                self (Path): 被调用的目录路径。
                *args (Any): Path.mkdir 的位置参数。
                **kwargs (Any): Path.mkdir 的关键字参数。

            Raises:
                OSError: 模拟文件系统拒绝创建目录。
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
    """验证文件写入失败时日志仍保留在内存并发出错误提示。

    Args:
        monkeypatch (pytest.MonkeyPatch): 隔离工作目录并模拟文件打开失败。
        capsys (pytest.CaptureFixture[str]): 捕获写入失败时的 stderr 提示。
    """
    # 使用独立目录，避免本测试与其他日志文件相互影响。
    original_cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as temp_dir:
        monkeypatch.chdir(Path(temp_dir))
        logger = TuiLocalLogger("write_failure")

        def fail_open(*args: Any, **kwargs: Any) -> Any:
            """模拟日志文件打开失败。

            Args:
                *args (Any): open 的位置参数。
                **kwargs (Any): open 的关键字参数。

            Raises:
                OSError: 模拟文件系统无法打开日志文件。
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
