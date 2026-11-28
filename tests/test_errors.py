"""测试 ``plugin_os_sdk`` 对外提供的异常类型。

测试覆盖异常继承关系、构造参数属性、格式化消息和常规异常传播。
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
    """验证 manifest 校验异常会保留消息和参数。

    Returns:
        无返回值。
    """
    error = ManifestValidationError("invalid manifest")

    assert isinstance(error, Exception)
    assert str(error) == "invalid manifest"
    assert error.args == ("invalid manifest",)


def test_unsupported_manifest_version_is_validation_error() -> None:
    """验证不支持版本异常继承自 manifest 校验异常。

    Returns:
        无返回值。
    """
    error = UnsupportedManifestVersion("unsupported manifest version")

    assert isinstance(error, ManifestValidationError)
    assert str(error) == "unsupported manifest version"


def test_ambiguous_capability_attributes_and_message() -> None:
    """验证能力歧义异常会保留请求名称和匹配结果。

    Returns:
        无返回值。
    """
    matches = ["storage.blob", "storage.file"]
    error = AmbiguousCapability("storage", matches)

    assert error.capability == "storage"
    assert error.matches is matches
    assert str(error) == (
        "capability 'storage' is ambiguous across domains: "
        "['storage.blob', 'storage.file']; specify domain explicitly"
    )


def test_ambiguous_capability_can_be_raised() -> None:
    """验证能力歧义异常可以引发并由 pytest 捕获。

    Returns:
        无返回值。
    """
    with pytest.raises(AmbiguousCapability, match="ambiguous across domains"):
        raise AmbiguousCapability("network", ["network.http", "network.tcp"])


def test_capability_unavailable_preserves_message() -> None:
    """验证能力不可用异常会保留消息和参数。

    Returns:
        无返回值。
    """
    error = CapabilityUnavailable("capability unavailable")

    assert str(error) == "capability unavailable"
    assert error.args == ("capability unavailable",)


def test_plugin_permission_error_attributes_and_message() -> None:
    """验证权限异常会保留操作详情和格式化后的消息。

    Returns:
        无返回值。
    """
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
    """验证权限异常可以引发并由 pytest 捕获。

    Returns:
        无返回值。
    """
    with pytest.raises(PluginPermissionError, match="permission denied"):
        raise PluginPermissionError("subprocess", "python", [])
