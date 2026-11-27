"""
@file: src/plugin_os_sdk/manifest.py
@brief: 定义 SDK manifest 的版本化数据模型和解析接口。
@details:
- ManifestBase: 所有 manifest 版本根模型的公共基类。
- PluginManifest: manifest schema v1 的根模型。
- RequiresSpec: manifest 中 requires 字段的模型。
- ProvidesSpec: manifest 中 provides 字段的模型。
- StorageSpec: manifest 中 storage 字段的模型。
- PermissionsSpec: manifest 中 permissions 字段的模型。
- NetworkAllowlist: manifest 中 permissions.network 字段的模型。
- register_manifest_parser: 注册 manifest 主版本对应的解析器。
- parse_manifest: 根据 manifest_version 将 TOML 字典解析为对应的 manifest 模型。
- load_manifest: 从文件加载并解析 manifest。
- MANIFEST_PARSERS: 支持的 manifest 主版本与解析器映射。
- PLUGIN_ID_RE: 插件 ID 正则表达式。
- CAPABILITY_TAG_RE: 能力标签正则表达式。
- SEMVER_RE: SemVer 版本号正则表达式。
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, cast

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from .errors import ManifestValidationError, UnsupportedManifestVersion

PLUGIN_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
"""插件 ID 的正则表达式。插件 ID 长度为 2 到 64 个字符。"""

CAPABILITY_TAG_RE = re.compile(r"^capability:[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
"""能力标签的正则表达式，例如 capability:network.http。"""

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
"""语义化版本号的正则表达式。"""


class ManifestBase(BaseModel):
    """所有 manifest 版本根模型的公共基类。

    Attributes:
        model_config (dict): 禁止额外字段并冻结模型。

    """

    model_config = {"extra": "forbid", "frozen": True}


class RequiresSpec(BaseModel):
    """manifest 中的 requires 字段模型。

    Attributes:
        hard (list[str]): 硬依赖的插件 ID 列表。
        soft (list[str]): 软依赖的能力标签列表。
        model_config (dict): 禁止额外字段并冻结模型。

    Raises:
        ValueError: hard 或 soft 列表中存在重复项或无效值时抛出。

    Functions:
        _validate_hard: 验证硬依赖列表中的插件 ID。
        _validate_soft: 验证软依赖列表中的能力标签。
    """

    model_config = {"extra": "forbid", "frozen": True}

    hard: list[str] = Field(default_factory=list)
    soft: list[str] = Field(default_factory=list)

    @field_validator("hard")
    @classmethod
    def _validate_hard(cls, value: list[str]) -> list[str]:
        """验证硬依赖列表中的插件 ID。

        Args:
            value (list[str]): 硬依赖插件 ID 列表。

        Returns:
            list[str]: 验证后的插件 ID 列表。

        Raises:
            ValueError: 列表包含重复项或无效插件 ID 时抛出。
        """

        if len(value) != len(set(value)):
            raise ValueError("requires.hard contains duplicate plugin ids")

        for plugin_id in value:
            if not PLUGIN_ID_RE.fullmatch(plugin_id):
                raise ValueError(f"invalid plugin id in requires.hard: {plugin_id!r}")

        return value

    @field_validator("soft")
    @classmethod
    def _validate_soft(cls, value: list[str]) -> list[str]:
        """验证软依赖列表中的能力标签。

        Args:
            value (list[str]): 软依赖能力标签列表。

        Returns:
            list[str]: 验证后的能力标签列表。

        Raises:
            ValueError: 列表包含重复项或无效能力标签时抛出。
        """

        if len(value) != len(set(value)):
            raise ValueError("requires.soft contains duplicate capability tags")

        for tag in value:
            if not CAPABILITY_TAG_RE.fullmatch(tag):
                raise ValueError(f"invalid capability tag in requires.soft: {tag!r}")

        return value


class ProvidesSpec(BaseModel):
    """manifest 中的 provides 字段模型。

    Attributes:
        capabilities (list[str]): 提供的能力标签列表。
        model_config (dict): Pydantic 模型配置，禁止额外字段并冻结模型。

    Raises:
        ValueError: capabilities 列表中包含重复项或无效能力标签时抛出。

    Functions:
        _validate_caps: 验证 capabilities 列表中的能力标签。
    """

    model_config = {"extra": "forbid", "frozen": True}

    capabilities: list[str] = Field(default_factory=list)

    @field_validator("capabilities")
    @classmethod
    def _validate_caps(cls, value: list[str]) -> list[str]:
        """验证 capabilities 列表中的能力标签。

        Args:
            value (list[str]): 提供的能力标签列表。

        Returns:
            list[str]: 验证后的能力标签列表。

        Raises:
            ValueError: 列表包含重复项或无效能力标签时抛出。
        """

        if len(value) != len(set(value)):
            raise ValueError("provides.capabilities contains duplicate tags")

        for tag in value:
            if not CAPABILITY_TAG_RE.fullmatch(tag):
                raise ValueError(
                    f"invalid capability tag in provides.capabilities: {tag!r}"
                )

        return value


class StorageSpec(BaseModel):
    """manifest 中的 storage 字段模型。

    Attributes:
        required (bool): 是否需要存储。
        quota_mb (int | None): 存储配额，单位为 MB。
        model_config (dict): Pydantic 模型配置，禁止额外字段并冻结模型。

    Raises:
        ValueError: required=false 时设置 quota_mb，或 quota_mb 小于 1 时抛出。

    Functions:
        _quota_requires_storage: 验证 quota_mb 是否需要 required=true。
    """

    model_config = {"extra": "forbid", "frozen": True}

    required: bool = True
    quota_mb: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _quota_requires_storage(self) -> StorageSpec:
        """验证设置存储配额时是否声明需要存储。

        Returns:
            StorageSpec: 验证后的 StorageSpec 实例。

        Raises:
            ValueError: required=false 且设置了 quota_mb 时抛出。
        """

        if not self.required and self.quota_mb is not None:
            raise ValueError(
                "storage.quota_mb cannot be set when storage.required=false"
            )

        return self


class NetworkAllowlist(BaseModel):
    """manifest 中 permissions.network 字段的允许列表模型。

    Attributes:
        allow (list[str]): 允许访问的网络地址列表。
        model_config (dict): Pydantic 模型配置，禁止额外字段并冻结模型。

    Raises:
        ValueError: allow 列表为空时抛出。


    """

    model_config = {"extra": "forbid", "frozen": True}

    allow: list[str] = Field(..., min_length=1)


class PermissionsSpec(BaseModel):
    """manifest 中的 permissions 字段模型。

    Attributes:
        fs_read (list[str]): 允许读取的文件系统路径列表。
        fs_write (list[str]): 允许写入的文件系统路径列表。
        network (bool | NetworkAllowlist): 网络访问权限。
        env (list[str]): 允许访问的环境变量名称列表。
        subprocess (bool): 是否允许启动子进程。
        allow_degraded_sandbox (bool): 是否允许降级沙箱模式运行。
        model_config (dict): Pydantic 模型配置，禁止额外字段并冻结模型。


    """

    model_config = {"extra": "forbid", "frozen": True}

    fs_read: list[str] = Field(default_factory=list)
    fs_write: list[str] = Field(default_factory=list)
    network: bool | NetworkAllowlist = False
    env: list[str] = Field(default_factory=list)
    subprocess: bool = False
    allow_degraded_sandbox: bool = False


class PluginManifest(ManifestBase):
    """manifest schema v1 的根模型。

    描述插件的元数据、入口、依赖、能力、存储需求和运行权限。
    该模型对应 manifest 主版本 1。

    Attributes:
        id (str): 插件唯一标识符。
        name (str): 插件名称。
        version (str): 插件自身的 SemVer 版本号。
        description (str | None): 可选的插件描述。
        author (str | None): 可选的作者名称。
        license (str | None): 可选的许可证标识或名称。
        execution (Literal["subprocess"]): 插件执行方式，目前仅支持 subprocess。
        entry_module (str): 插件入口模块名称。
        entry_class (str): 插件入口类名称。
        requires (RequiresSpec): 插件的硬依赖和软依赖。
        provides (ProvidesSpec): 插件提供的能力标签。
        startup_priority (int): 插件启动优先级，范围为 -1000 到 1000。
        auto_start (bool): 宿主启动时是否自动启动插件。
        manifest_version (str): manifest 格式版本，必须属于 1.x。
        api_version (str): 插件要求的 SDK API 版本范围。
        engines_host (str): 插件要求的宿主版本范围。
        storage (StorageSpec): 插件的存储需求和配额。
        permissions (PermissionsSpec): 插件运行所需的权限。
        config_schema (str | None): 可选的插件配置 schema 路径或标识。

    Raises:
        ValueError: 字段格式或模型级约束校验失败时抛出。

    Functions:
        _validate_id: 验证插件 ID 格式。
        _validate_semver: 验证插件版本号是否符合 SemVer 格式。
        _validate_manifest_version: 验证 manifest 版本是否属于 1.x。
        _validate_specifier: 验证 API 或宿主版本范围表达式。
        _no_self_dependency: 验证插件没有硬依赖自身。
    """

    id: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    version: str
    description: str | None = Field(default=None, max_length=1024)
    author: str | None = Field(default=None, max_length=128)
    license: str | None = Field(default=None, max_length=64)

    execution: Literal["subprocess"] = "subprocess"

    entry_module: str = Field(..., min_length=1)
    entry_class: str = Field(..., min_length=1)

    requires: RequiresSpec = Field(default_factory=RequiresSpec)
    provides: ProvidesSpec = Field(default_factory=ProvidesSpec)

    startup_priority: int = Field(default=0, ge=-1000, le=1000)
    auto_start: bool = True

    manifest_version: str = "1.0"
    api_version: str = ">=1.0,<2.0"
    engines_host: str = ">=1.0,<2.0"

    storage: StorageSpec = Field(default_factory=StorageSpec)
    permissions: PermissionsSpec = Field(default_factory=PermissionsSpec)
    config_schema: str | None = Field(default=None, max_length=256)

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        """验证插件 ID 格式。

        Args:
            value (str): 待验证的插件 ID。

        Returns:
            str: 验证后的插件 ID。

        Raises:
            ValueError: 插件 ID 不符合规定格式时抛出。
        """

        if not PLUGIN_ID_RE.fullmatch(value):
            raise ValueError("plugin id must match ^[a-z][a-z0-9_]{1,63}$")

        return value

    @field_validator("version")
    @classmethod
    def _validate_semver(cls, value: str) -> str:
        """验证插件版本是否符合 SemVer 格式。

        Args:
            value (str): 待验证的插件版本号。

        Returns:
            str: 验证后的插件版本号。

        Raises:
            ValueError: 版本号不是 SemVer 格式时抛出。
        """

        if not SEMVER_RE.fullmatch(value):
            raise ValueError(f"version must be SemVer: {value!r}")

        return value

    @field_validator("manifest_version")
    @classmethod
    def _validate_manifest_version(cls, value: str) -> str:
        """验证 manifest 版本是否属于宿主支持的 1.x 系列。

        Args:
            value (str): 待验证的 manifest 版本号。

        Returns:
            str: 验证后的 manifest 版本号。

        Raises:
            ValueError: manifest 版本不是 1.x 格式时抛出。
        """

        if not re.fullmatch(r"1\.\d+", value):
            raise ValueError(
                f"unsupported manifest_version (host supports 1.x): {value!r}"
            )

        return value

    @field_validator("api_version", "engines_host")
    @classmethod
    def _validate_specifier(cls, value: str) -> str:
        """验证 API 或宿主版本范围表达式。

        Args:
            value (str): 待验证的版本范围表达式。

        Returns:
            str: 验证后的版本范围表达式。

        Raises:
            ValueError: 版本范围表达式无效时抛出。
        """

        try:
            SpecifierSet(value)
        except InvalidSpecifier as error:
            raise ValueError(
                f"invalid version specifier: {value!r} ({error})"
            ) from error

        return value

    @model_validator(mode="after")
    def _no_self_dependency(self) -> PluginManifest:
        """验证插件不能硬依赖自身。

        Returns:
            PluginManifest: 验证后的 PluginManifest 实例。

        Raises:
            ValueError: 插件 ID 出现在 requires.hard 中时抛出。
        """

        if self.id in self.requires.hard:
            raise ValueError(f"plugin {self.id!r} cannot hard-depend on itself")

        return self


ManifestParser = Callable[[dict[str, Any]], ManifestBase]
"""将 TOML 字典解析为 ManifestBase 子类实例的解析器类型。"""


MANIFEST_PARSERS: dict[str, ManifestParser] = {
    "1": PluginManifest.model_validate,
}
"""manifest 主版本号到解析器的映射。"""


def register_manifest_parser(
    major: str,
    parser: ManifestParser,
) -> None:
    """注册 manifest 主版本对应的解析器。

    Args:
        major (str): manifest 主版本号，例如 "1" 或 "2"。
        parser (ManifestParser): 接收 TOML 字典并返回 ManifestBase 实例的解析器。

    Raises:
        ValueError: 指定主版本已经注册解析器时抛出。
    """

    if major in MANIFEST_PARSERS:
        raise ValueError(
            f"manifest parser for major version {major!r} is already registered"
        )

    MANIFEST_PARSERS[major] = parser


def parse_manifest(toml_dict: dict[str, Any]) -> PluginManifest:
    """将 TOML 字典解析为对应版本的 manifest 模型。

    Args:
        toml_dict (dict[str, Any]): TOML 字典。

    Returns:
        PluginManifest: 与 manifest 主版本对应的模型实例。

    Raises:
        UnsupportedManifestVersion:
            manifest_version 不是字符串，或主版本没有注册解析器时抛出。
        ManifestValidationError: Pydantic 模型校验失败时抛出。
    """

    manifest_version = toml_dict.get("manifest_version", "1.0")

    if not isinstance(manifest_version, str):
        raise UnsupportedManifestVersion(
            f"manifest_version must be a string: {manifest_version!r}"
        )

    major = manifest_version.split(".", maxsplit=1)[0]
    parser = MANIFEST_PARSERS.get(major)

    if parser is None:
        raise UnsupportedManifestVersion(
            f"unsupported manifest major version {major!r}"
        )

    try:
        return cast(PluginManifest, parser(toml_dict))
    except ValidationError as error:
        raise ManifestValidationError(str(error)) from error


def load_manifest(path: str | Path) -> PluginManifest:
    """从文件加载 manifest 并解析为对应版本的模型。

    Args:
        path (str | Path): manifest TOML 文件路径。

    Returns:
        PluginManifest: 与文件中 manifest 主版本对应的模型实例。

    Raises:
        FileNotFoundError: manifest 文件不存在时抛出。
        tomllib.TOMLDecodeError: 文件内容不是有效 TOML 时抛出。
        UnsupportedManifestVersion: manifest 版本不支持时抛出。
        ManifestValidationError: manifest 数据校验失败时抛出。
    """

    manifest_path = Path(path)

    with manifest_path.open("rb") as file:
        data = tomllib.load(file)

    return parse_manifest(data)
