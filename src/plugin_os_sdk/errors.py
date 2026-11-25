class ManifestValidationError(Exception):
    """manifest 校验失败。对应宿主 ERROR kind: invalid_manifest。"""


class UnsupportedManifestVersion(ManifestValidationError):
    """manifest_version 不在宿主支持范围内。对应 ERROR kind: unsupported_manifest_version。"""


class AmbiguousCapability(Exception):
    """resolve_capability 在省略 domain 时匹配到多个 capability。"""

    def __init__(self, capability: str, matches: list[str]) -> None:
        self.capability = capability
        self.matches = matches
        super().__init__(
            f"capability {capability!r} is ambiguous across domains: {matches}; "
            "specify domain explicitly"
        )


class CapabilityUnavailable(Exception):
    """软依赖的 capability 在运行期不可用。"""


class PluginPermissionError(PermissionError):
    """SDK 包装的敏感操作被 manifest 权限拒绝。"""

    def __init__(self, op: str, target: str, declared: list[str]) -> None:
        self.op = op
        self.target = target
        self.declared = declared
        super().__init__(
            f"permission denied for {op} on {target!r}; declared: {declared}"
        )
