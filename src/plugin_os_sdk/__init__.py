"""
@file: src/plugin_os_sdk/__init__.py
@brief: 定义 plugin_os_sdk 的公共导入接口。
@details:
- BasePlugin 和各 Facade/Context 协议：插件基类及宿主能力接口。
- Manifest 模型和解析函数：插件 Manifest 的数据模型、加载与解析接口。
- 异常类型：Manifest、能力解析和权限相关异常。
- LogExtra 和 TuiLocalLogger：日志扩展字段基类及 TUI 本地日志实现。
"""

from .ctx import (
    BasePlugin,
    CapabilityProxy,
    FsFacade,
    LoggerFacade,
    NetFacade,
    PluginContext,
    StorageFacade,
)
from .errors import (
    AmbiguousCapability,
    CapabilityUnavailable,
    ManifestValidationError,
    PluginPermissionError,
    UnsupportedManifestVersion,
)
from .log import LogExtra, TuiLocalLogger
from .manifest import (
    NetworkAllowlist,
    PermissionsSpec,
    PluginManifest,
    ProvidesSpec,
    RequiresSpec,
    StorageSpec,
    load_manifest,
    parse_manifest,
)

__all__ = [
    "AmbiguousCapability",
    "BasePlugin",
    "CapabilityProxy",
    "CapabilityUnavailable",
    "FsFacade",
    "LogExtra",
    "LoggerFacade",
    "ManifestValidationError",
    "NetFacade",
    "NetworkAllowlist",
    "PermissionsSpec",
    "PluginContext",
    "PluginManifest",
    "PluginPermissionError",
    "ProvidesSpec",
    "RequiresSpec",
    "StorageFacade",
    "StorageSpec",
    "TuiLocalLogger",
    "UnsupportedManifestVersion",
    "load_manifest",
    "parse_manifest",
]
"""通过 plugin_os_sdk 包公开的类、协议、异常和函数。"""
