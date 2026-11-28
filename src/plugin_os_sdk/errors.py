"""Plugin OS SDK 引发的异常类型。

这些异常用于区分无效 manifest、不支持的 manifest 版本、存在歧义或不可用的能力，
以及被插件权限拒绝的操作。
"""


class ManifestValidationError(Exception):
    """插件 manifest 未通过校验时引发。

    对应的宿主错误类型为 ``invalid_manifest``。
    """


class UnsupportedManifestVersion(ManifestValidationError):
    """宿主不支持指定 manifest 版本时引发。

    对应的宿主错误类型为 ``unsupported_manifest_version``。
    """


class AmbiguousCapability(Exception):
    """能力名称在多个域中都匹配时引发。

    Attributes:
        capability: 未指定域时请求的能力名称。
        matches: 在多个域中匹配到的能力名称。
    """

    def __init__(self, capability: str, matches: list[str]) -> None:
        """使用请求的名称和匹配结果初始化歧义异常。

        Args:
            capability: 未指定域时请求的能力名称。
            matches: 在多个域中匹配到的能力名称。

        """
        self.capability = capability
        self.matches = matches
        super().__init__(
            f"capability {capability!r} is ambiguous across domains: {matches}; "
            "specify domain explicitly"
        )


class CapabilityUnavailable(Exception):
    """软依赖能力在运行时不可用时引发。"""


class PluginPermissionError(PermissionError):
    """manifest 权限禁止敏感 SDK 操作时引发。

    Attributes:
        op: 正在尝试执行的操作。
        target: 操作所针对的资源。
        declared: 插件声明的权限。
    """

    def __init__(self, op: str, target: str, declared: list[str]) -> None:
        """使用操作和权限声明详情初始化权限异常。

        Args:
            op: 正在尝试执行的操作。
            target: 操作所针对的资源。
            declared: 插件声明的权限。

        """

        self.op = op
        self.target = target
        self.declared = declared
        super().__init__(
            f"permission denied for {op} on {target!r}; declared: {declared}"
        )
