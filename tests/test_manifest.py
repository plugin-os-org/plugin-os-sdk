"""
@file tests/test_manifest.py
@brief: 使用 pytest 框架 测试插件 Manifest 的解析和验证逻辑。
@details:
- test_valid_manifest: 测试完全合法的 Manifest 解析。
- test_invalid_id_rejected: 测试非法 ID 的拒绝情况。
- test_non_semver_version_rejected: 测试非 SemVer 版本的拒绝情况。
- test_self_dependency_rejected: 测试插件自依赖的拒绝情况。
- test_quota_conflict_rejected: 测试配额冲突的拒绝情况。
- test_network_allowlist_accepted: 测试网络权限的白名单对象形态。
- test_unsupported_manifest_major_rejected: 测试不支持的 Manifest 主版本的拒绝情况。
- test_invalid_capability_tag_rejected: 测试非法能力标签的拒绝情况。
- test_specifier_requires_pep440_comma: 测试 PEP 440 版本规范的逗号分隔要求。
- test_specifier_comma_accepted: 测试合法的逗号分隔版本范围。
- test_duplicate_dependencies_rejected: 测试重复依赖的拒绝情况。
- test_invalid_hard_dependency_rejected: 测试非法硬依赖 ID 的拒绝情况。
- test_duplicate_capabilities_rejected: 测试重复提供能力标签的拒绝情况。
- test_non_string_manifest_version_rejected: 测试非字符串 manifest_version 的拒绝情况。
- test_manifest_parser_registration: 测试自定义 Manifest 解析器的注册和调用。
- test_duplicate_manifest_parser_registration_rejected: 测试重复注册解析器的拒绝情况。
- test_load_manifest: 测试从 TOML 文件加载合法 Manifest。
- test_load_manifest_file_errors: 测试 Manifest 文件不存在和 TOML 格式错误的异常。
- test_invalid_manifest_version_format_rejected: 测试非 1.x 格式 manifest_version 的拒绝情况。

"""

import tempfile
import tomllib
from pathlib import Path
from typing import Any

import pytest

from plugin_os_sdk import manifest as manifest_module
from plugin_os_sdk.errors import ManifestValidationError, UnsupportedManifestVersion
from plugin_os_sdk.manifest import (
    ManifestBase,
    NetworkAllowlist,
    PluginManifest,
    load_manifest,
    parse_manifest,
    register_manifest_parser,
)


def _valid_dict(**overrides: dict[Any, Any] | None | Any) -> dict[str, Any]:
    """构造可供校验测试复用的合法 Manifest 数据。

    Args:
        **overrides (dict[Any, Any] | None | Any): 覆盖基准字段的自定义值。

    Returns:
        dict[str, Any]: 包含必需字段和有效默认值的 Manifest 字典。
    """
    # 默认数据保持完整有效，使各测试只需覆盖正在验证的字段。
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
    # 使用 update 保留其余基准字段，避免每个负向用例重复构造完整数据。
    base.update(overrides)
    return base


def test_valid_manifest() -> None:
    """验证合法 Manifest 可解析，且核心嵌套字段保持预期值。"""
    # 用完整基准数据走公共解析入口，验证返回模型而非原始字典。
    m = parse_manifest(_valid_dict())
    assert m.id == "image_resizer"
    # 同时检查权限、依赖、能力和存储等嵌套对象的解析结果。
    assert m.permissions.network is True
    assert m.requires.hard == ["auth_service"]
    assert m.provides.capabilities == ["capability:image.resize"]
    assert m.storage.quota_mb == 100


def test_invalid_id_rejected() -> None:
    """验证插件 ID 不接受大写字母、连字符或数字开头。

    Raises:
        ManifestValidationError: 任一 ID 不符合插件 ID 格式时抛出。
    """
    # 大写和连字符违反 ID 字符集要求。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(id="Image-Resizer"))  # 包含大写和连字符
    # 数字开头违反 ID 首字符要求。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(id="123_plugin"))  # 数字开头


def test_non_semver_version_rejected() -> None:
    """验证插件版本必须包含完整的 SemVer 主、次、补丁段。

    Raises:
        ManifestValidationError: 版本缺少补丁段或带有不支持的前缀时抛出。
    """
    # 缺少补丁版本的字符串不是完整 SemVer。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(version="1.2"))  # 缺少补丁版本
    # 当前校验不接受在 SemVer 前添加 v 前缀。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(version="v1.2.0"))  # 包含前缀 v


def test_self_dependency_rejected() -> None:
    """验证插件声明自身为硬依赖时被拒绝。

    Raises:
        ManifestValidationError: 硬依赖列表包含当前插件 ID 时抛出。
    """
    # requires.hard 使用与 Manifest id 相同的值，触发自依赖校验。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(requires={"hard": ["image_resizer"], "soft": []}))


def test_quota_conflict_rejected() -> None:
    """验证未声明需要存储时不能同时指定配额。

    Raises:
        ManifestValidationError: storage.required 为 False 且 quota_mb 已设置时抛出。
    """
    # 配额与 required=False 冲突，应由存储模型校验拒绝。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(storage={"required": False, "quota_mb": 100}))


def test_network_allowlist_accepted() -> None:
    """验证网络权限的白名单对象会解析为 NetworkAllowlist。

    Returns:
        None: 通过对解析结果的类型和 allow 列表断言验证行为。
    """
    # 对象形式的 network 权限应保留为结构化白名单模型。
    m = parse_manifest(
        _valid_dict(permissions={"network": {"allow": ["api.example.com"]}})
    )
    assert isinstance(m.permissions.network, NetworkAllowlist)
    assert m.permissions.network.allow == ["api.example.com"]


def test_unsupported_manifest_major_rejected() -> None:
    """验证未注册的 Manifest 主版本在模型校验前被拒绝。

    Raises:
        UnsupportedManifestVersion: manifest_version 主版本没有解析器时抛出。
    """
    # 主版本 2 尚未注册，解析器分派阶段应报出专用版本异常。
    with pytest.raises(UnsupportedManifestVersion):
        parse_manifest(_valid_dict(manifest_version="2.0"))


def test_invalid_capability_tag_rejected() -> None:
    """验证提供和依赖的能力标签均须符合统一格式。

    Raises:
        ManifestValidationError: 缺少前缀或标签结构不合法时抛出。
    """
    # provides.capabilities 缺少必需的 capability: 前缀。
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(provides={"capabilities": ["image.resize"]})
        )  # 缺少 capability: 前缀
        # requires.soft 的标签不能用连字符替代规定的域/能力分隔结构。
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(requires={"soft": ["capability:image-resize"]})
        )  # 包含连字符


def test_specifier_requires_pep440_comma() -> None:
    """验证多个版本约束必须使用 PEP 440 逗号分隔。

    Raises:
        ManifestValidationError: API 或宿主版本范围采用空格分隔时抛出。
    """
    # api_version 和 engines_host 共用同一版本范围校验器。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(api_version=">=1.0 <2.0"))
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(engines_host=">=1.0 <2.0"))


def test_specifier_comma_accepted() -> None:
    """验证逗号分隔的 PEP 440 版本范围可通过解析。

    Returns:
        None: 通过断言确认解析模型保留输入的版本范围。
    """
    m = parse_manifest(_valid_dict(api_version=">=1.0,<2.0"))
    assert m.api_version == ">=1.0,<2.0"


def test_duplicate_dependencies_rejected() -> None:
    """验证硬依赖 ID 和软依赖能力标签列表均拒绝重复项。

    Raises:
        ManifestValidationError: 任一依赖列表包含重复元素时抛出。
    """
    # 硬依赖列表中的重复插件 ID 不允许出现。
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(requires={"hard": ["auth_service", "auth_service"], "soft": []})
        )
    # 软依赖列表中的重复能力标签同样不允许出现。
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(
                requires={"hard": [], "soft": ["capability:a.b", "capability:a.b"]}
            )
        )


def test_invalid_hard_dependency_rejected() -> None:
    """验证硬依赖 ID 遵循与插件自身 ID 相同的格式约束。

    Raises:
        ManifestValidationError: 硬依赖 ID 含有非法字符时抛出。
    """
    # 大写字母和连字符均不属于硬依赖 ID 的允许字符。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(requires={"hard": ["Invalid-ID"], "soft": []}))


def test_duplicate_capabilities_rejected() -> None:
    """验证同一能力不能在 provides.capabilities 中重复声明。

    Raises:
        ManifestValidationError: 提供的能力列表存在重复标签时抛出。
    """
    # 完全相同的 capability 标签重复出现，应触发重复项校验。
    with pytest.raises(ManifestValidationError):
        parse_manifest(
            _valid_dict(
                provides={
                    "capabilities": [
                        "capability:image.resize",
                        "capability:image.resize",
                    ]
                }
            )
        )


def test_non_string_manifest_version_rejected() -> None:
    """验证 manifest_version 在解析器分派前必须为字符串。

    Raises:
        UnsupportedManifestVersion: manifest_version 类型不是字符串时抛出。
    """
    # 数值类型无法安全用于主版本分派，应报告版本类型错误。
    with pytest.raises(UnsupportedManifestVersion, match="must be a string"):
        parse_manifest(_valid_dict(manifest_version=1.0))


def test_invalid_manifest_version_format_rejected() -> None:
    """验证已支持主版本中的次版本仍须符合 1.x 格式。

    Raises:
        ManifestValidationError: manifest_version 不是 1.数字 格式时抛出。
    """
    # 主版本 1 会进入 v1 模型校验，非法次版本由字段校验器拒绝。
    with pytest.raises(ManifestValidationError):
        parse_manifest(_valid_dict(manifest_version="1.invalid"))


def test_manifest_parser_registration(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证新主版本解析器可注册并参与解析器分派。

    Args:
        monkeypatch (pytest.MonkeyPatch): 隔离全局解析器注册表，防止污染其他测试。
    """
    # 使用注册表副本，使本测试注册的解析器不会影响其他用例。
    monkeypatch.setattr(
        manifest_module, "MANIFEST_PARSERS", dict(manifest_module.MANIFEST_PARSERS)
    )

    def parse_custom_manifest(_: dict[str, Any]) -> ManifestBase:
        """解析自定义版本测试输入并返回可校验的模型。

        Args:
            _ (dict[str, Any]): 由解析器分派传入的 Manifest 字典。

        Returns:
            ManifestBase: 用于验证解析器被调用的有效 Manifest 实例。
        """
        return PluginManifest.model_validate(_valid_dict())

    # 注册主版本 2 后，用该版本输入验证自定义解析器被选中。
    register_manifest_parser("2", parse_custom_manifest)

    parsed = parse_manifest({"manifest_version": "2.0"})
    assert isinstance(parsed, PluginManifest)
    assert parsed.id == "image_resizer"


def test_duplicate_manifest_parser_registration_rejected() -> None:
    """验证相同主版本号的解析器不能被重复注册。

    Raises:
        ValueError: 目标主版本已经存在解析器时抛出。
    """
    # v1 解析器已在模块初始化时注册，再次注册应失败。
    with pytest.raises(ValueError, match="already registered"):
        register_manifest_parser("1", PluginManifest.model_validate)


def test_load_manifest() -> None:
    """验证 load_manifest 从 TOML 文件加载并解析 Manifest。

    Notes:
        临时目录用于隔离文件系统状态，并在测试结束时自动清理。
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        manifest_path = Path(temp_dir) / "manifest.toml"
        # 省略可选字段，确认解析器仍会应用模型默认值。
        manifest_path.write_text(
            """
id = "image_resizer"
name = "Image Resizer"
version = "1.2.0"
entry_module = "image_resizer.plugin"
entry_class = "ImageResizerPlugin"
""",
            encoding="utf-8",
        )

        # 通过公开加载函数验证文件读取、TOML 解码和模型解析链路。
        parsed = load_manifest(manifest_path)

        assert parsed.id == "image_resizer"
        assert parsed.manifest_version == "1.0"


def test_load_manifest_file_errors() -> None:
    """验证加载函数分别保留文件系统和 TOML 解码异常。

    Notes:
        两种失败使用同一隔离目录，但通过不同文件状态触发。
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        # 不存在的路径应由文件系统抛出 FileNotFoundError。
        with pytest.raises(FileNotFoundError):
            load_manifest(temp_path / "missing.toml")

        invalid_toml_path = temp_path / "invalid.toml"
        invalid_toml_path.write_text("id = [", encoding="utf-8")
        # 文件存在但 TOML 语法损坏时，应由 tomllib 抛出解码异常。
        with pytest.raises(tomllib.TOMLDecodeError):
            load_manifest(invalid_toml_path)
