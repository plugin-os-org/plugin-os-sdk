"""plugin_os_sdk 包的公共导入接口。

此包重新导出插件协议、manifest 模型及解析函数、SDK 异常类型和日志工具，
供插件开发者使用。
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
