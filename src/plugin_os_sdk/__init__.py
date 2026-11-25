"""plugin_os_sdk 的核心模块,引出了插件开发所需的基础类,协议,错误类型和工具函数."""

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
from .log import LogExtra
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
from .tui_ctx import TuiContext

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
    "TuiContext",
    "UnsupportedManifestVersion",
    "load_manifest",
    "parse_manifest",
]
