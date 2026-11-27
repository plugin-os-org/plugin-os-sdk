"""
@file tests/test_errors.py
@brief: 使用 pytest 框架测试 plugin_os_sdk 的异常类型。
@details:
- test_manifest_validation_error: 测试 Manifest 校验异常的类型、消息和参数。
- test_unsupported_manifest_version_is_validation_error: 测试不支持的 Manifest 版本异常继承关系。
- test_ambiguous_capability_attributes_and_message: 测试能力歧义异常的属性和消息。
- test_ambiguous_capability_can_be_raised: 测试能力歧义异常可正常抛出。
- test_capability_unavailable_preserves_message: 测试能力不可用异常保留消息和参数。
- test_plugin_permission_error_attributes_and_message: 测试插件权限异常的属性和消息。
- test_plugin_permission_error_can_be_raised: 测试插件权限异常可正常抛出。

"""

import pytest

from plugin_os_sdk.errors import (
    AmbiguousCapability,
    CapabilityUnavailable,
    ManifestValidationError,
    PluginPermissionError,
    UnsupportedManifestVersion,
)


def test_manifest_validation_error() -> None:
    """Manifest 校验异常应保留消息和异常参数。"""
    error = ManifestValidationError("invalid manifest")

    assert isinstance(error, Exception)
    assert str(error) == "invalid manifest"
    assert error.args == ("invalid manifest",)


def test_unsupported_manifest_version_is_validation_error() -> None:
    """不支持的 Manifest 版本异常应继承 Manifest 校验异常。"""
    error = UnsupportedManifestVersion("unsupported manifest version")

    assert isinstance(error, ManifestValidationError)
    assert str(error) == "unsupported manifest version"


def test_ambiguous_capability_attributes_and_message() -> None:
    """能力歧义异常应保留能力名、匹配列表和格式化消息。"""
    matches = ["storage.blob", "storage.file"]
    error = AmbiguousCapability("storage", matches)

    assert error.capability == "storage"
    assert error.matches is matches
    assert str(error) == (
        "capability 'storage' is ambiguous across domains: "
        "['storage.blob', 'storage.file']; specify domain explicitly"
    )


def test_ambiguous_capability_can_be_raised() -> None:
    """能力歧义异常应可通过 pytest.raises 捕获。"""
    with pytest.raises(AmbiguousCapability, match="ambiguous across domains"):
        raise AmbiguousCapability("network", ["network.http", "network.tcp"])


def test_capability_unavailable_preserves_message() -> None:
    """能力不可用异常应保留传入的消息和异常参数。"""
    error = CapabilityUnavailable("capability unavailable")

    assert str(error) == "capability unavailable"
    assert error.args == ("capability unavailable",)


def test_plugin_permission_error_attributes_and_message() -> None:
    """插件权限异常应保留操作、目标、声明权限和格式化消息。"""
    declared = ["fs_read:/data/input", "network:false"]
    error = PluginPermissionError("fs_read", "/data/secret", declared)

    assert isinstance(error, PermissionError)
    assert error.op == "fs_read"
    assert error.target == "/data/secret"
    assert error.declared is declared
    assert str(error) == (
        "permission denied for fs_read on '/data/secret'; "
        "declared: ['fs_read:/data/input', 'network:false']"
    )


def test_plugin_permission_error_can_be_raised() -> None:
    """插件权限异常应可通过 pytest.raises 捕获。"""
    with pytest.raises(PluginPermissionError, match="permission denied"):
        raise PluginPermissionError("subprocess", "python", [])
