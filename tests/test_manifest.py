from typing import Any

import pytest

from plugin_os_sdk.errors import ManifestValidationError, UnsupportedManifestVersion
from plugin_os_sdk.manifest import NetworkAllowlist, parse_manifest


def _valid_dict(**overrides: dict[Any, Any] | None | Any) -> dict[str, Any]:
    """构造一个合法的基准 Manifest 字典。"""
    base: dict[str, Any] = {
        "id": "image_resizer",
        "name": "Image Resizer",
        "version": "1.2.0",
        "entry_module": "image_resizer.plugin",
        "entry_class": "ImageResizerPlugin",
        "manifest_version": "1.0",
        "api_version": ">=1.0,<2.0",
        "engines_host": ">=1.0,<2.0",
        "requires": {"hard": ["auth_service"], "soft": ["capability:storage.blob"]},
        "provides": {"capabilities": ["capability:image.resize"]},
        "storage": {"required": True, "quota_mb": 100},
        "permissions": {
            "fs_read": ["/data/input"],
            "fs_write": ["/data/output"],
            "network": True,
            "env": ["API_KEY"],
            "subprocess": False,
        },
    }
    base.update(overrides)
    return base


def test_valid_manifest() -> None:
    """测试完全合法的 Manifest 解析。"""
    m = parse_manifest(_valid_dict())
    assert m.id == "image_resizer"
    assert m.permissions.network is True
    assert m.requires.hard == ["auth_service"]
    assert m.provides.capabilities == ["capability:image.resize"]
    assert m.storage.quota_mb == 100


def test_invalid_id_rejected() -> None:
    """ID 必须是小写字母开头，包含字母、数字和下划线。"""
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(id="Image-Resizer"))  # 包含大写和连字符
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(id="123_plugin"))  # 数字开头


def test_non_semver_version_rejected() -> None:
    """插件 version 必须是 SemVer。"""
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(version="1.2"))  # 缺少补丁版本
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(version="v1.2.0"))  # 包含前缀 v


def test_self_dependency_rejected() -> None:
    """插件不能硬依赖自己，否则会形成死锁。"""
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(requires={"hard": ["image_resizer"], "soft": []}))


def test_quota_conflict_rejected() -> None:
    """如果 storage.required=False，则不能设置 quota_mb。"""
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(storage={"required": False, "quota_mb": 100}))


def test_network_allowlist_accepted() -> None:
    """测试网络权限的白名单对象形态。"""
    m = parse_manifest(
        _valid_dict(permissions={"network": {"allow": ["api.example.com"]}})
    )
    assert isinstance(m.permissions.network, NetworkAllowlist)
    assert m.permissions.network.allow == ["api.example.com"]


def test_unsupported_manifest_major_rejected() -> None:
    """宿主目前只支持 manifest_version 1.x。"""
    with pytest.raises(UnsupportedManifestVersion):
        parse_manifest(_valid_dict(manifest_version="2.0"))


def test_invalid_capability_tag_rejected() -> None:
    """能力标签必须符合 capability:<domain>.<action> 格式。"""
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(provides={"capabilities": ["image.resize"]})
        )  # 缺少 capability: 前缀
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(requires={"soft": ["capability:image-resize"]})
        )  # 包含连字符


def test_specifier_requires_pep440_comma() -> None:
    """PEP 440 要求多个约束用逗号分隔；空格语法应被拒绝。"""
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(api_version=">=1.0 <2.0"))
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(engines_host=">=1.0 <2.0"))


def test_specifier_comma_accepted() -> None:
    """逗号分隔的合法版本范围。"""
    m = parse_manifest(_valid_dict(api_version=">=1.0,<2.0"))
    assert m.api_version == ">=1.0,<2.0"


def test_duplicate_dependencies_rejected() -> None:
    """硬依赖和软依赖均不允许重复项。"""
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(requires={"hard": ["auth_service", "auth_service"], "soft": []})
        )
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(
                requires={"hard": [], "soft": ["capability:a.b", "capability:a.b"]}
            )
        )
