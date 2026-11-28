"""提供给插件实现使用的协议和基类。

本模块定义 SDK 插件使用的插件上下文、宿主服务门面、能力接口和生命周期钩子。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CapabilityProxy(Protocol):
    """定义调用宿主或外部能力的接口。"""

    async def call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        """调用宿主或外部能力公开的方法。

        Args:
            method: 要调用的能力方法名称。
            params: 传递给该方法的参数。
            timeout: 可选超时时间，单位为秒。

        Returns:
            能力方法返回的结果。
        """
        ...


@runtime_checkable
class StorageFacade(Protocol):
    """定义供插件使用的宿主键值存储接口。"""

    async def get(self, key: str) -> Any | None:
        """从存储中读取一个值。

        Args:
            key: 要读取的键名。

        Returns:
            存储的值；键不存在时返回 ``None``。
        """
        ...

    async def get_many(self, keys: list[str]) -> dict[str, Any]:
        """通过一次请求读取多个值。

        Args:
            keys: 要读取的键名列表。

        Returns:
            键到值的映射；不存在的键对应 ``None``。
        """
        ...

    async def set(
        self, key: str, value: Any, idempotency_key: str | None = None
    ) -> None:
        """将值存储到指定键名下。

        Args:
            key: 要创建或更新的键名。
            value: 要存储的值。
            idempotency_key: 可选幂等键，用于保证操作的幂等性。

        Returns:
            无返回值。
        """
        ...

    async def set_many(self, items: dict[str, Any]) -> None:
        """通过一次请求存储多个键值对。

        Args:
            items: 要存储的键值映射。

        Returns:
            无返回值。
        """
        ...

    async def list(self, prefix: str) -> list[str]:
        """列出匹配指定前缀的存储键。

        Args:
            prefix: 返回键必须匹配的前缀。

        Returns:
            匹配的键名列表。
        """
        ...

    async def delete(self, key: str) -> None:
        """从存储中删除一个键。

        Args:
            key: 要删除的键名。

        Returns:
            无返回值。
        """
        ...


@runtime_checkable
class LoggerFacade(Protocol):
    """定义插件可用的宿主日志接口。"""

    def debug(self, message: str, extra: Any | None = None) -> None:
        """记录调试级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        ...

    def info(self, message: str, extra: Any | None = None) -> None:
        """记录信息级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        ...

    def warning(self, message: str, extra: Any | None = None) -> None:
        """记录警告级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        ...

    def error(self, message: str, extra: Any | None = None) -> None:
        """记录错误级别的消息。

        Args:
            message: 便于阅读的日志消息。
            extra: 与消息关联的可选结构化字段。

        Returns:
            无返回值。
        """
        ...


@runtime_checkable
class FsFacade(Protocol):
    """定义由宿主代理的文件读写接口。"""

    def read(self, path: str) -> bytes:
        """读取文件并以字节形式返回内容。

        Args:
            path: 要读取的文件路径。

        Returns:
            文件内容。
        """
        ...

    def write(self, path: str, data: bytes) -> None:
        """将字节写入文件。

        Args:
            path: 要写入的文件路径。
            data: 要写入的字节。

        Returns:
            无返回值。
        """
        ...


@runtime_checkable
class NetFacade(Protocol):
    """定义由宿主代理的 HTTP 请求接口。"""

    async def request(
        self,
        url: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | None = None,
    ) -> dict[str, Any]:
        """通过宿主发送 HTTP 请求。

        Args:
            url: 请求的 URL。
            method: HTTP 方法，默认为 ``"GET"``。
            headers: 可选请求标头。
            body: 可选请求正文。

        Returns:
            宿主返回的响应数据。
        """
        ...


class PluginContext(Protocol):
    """提供插件身份、配置和宿主服务。

    上下文提供当前插件的 ``plugin_id`` 和配置，以及宿主服务与能力解析功能。

    Attributes:
        config: 提供给插件的配置值。
    """

    plugin_id: str
    config: dict[str, Any]

    def get_service(self, name: str) -> Any | None:
        """按名称获取宿主提供的内部服务。

        Args:
            name: 服务名称，例如 ``"logger"`` 或 ``"storage"``。

        Returns:
            服务代理；服务不可用时返回 ``None``。
        """
        ...

    async def call(
        self,
        target: str,
        method: str,
        params: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> Any:
        """调用宿主或外部能力公开的方法。

        Args:
            target: 要调用的插件或宿主能力。
            method: 目标公开的方法。
            params: 传递给方法的参数。
            timeout: 请求超时时间，单位为秒，默认为 ``30.0``。

        Returns:
            目标方法返回的数据。
        """
        ...

    async def emit(self, topic: str, payload: dict[str, Any]) -> None:
        """向宿主发布事件。

        Args:
            topic: 事件主题。
            payload: 事件数据。

        Returns:
            无返回值。
        """
        ...

    async def subscribe(
        self, topic: str, handler: Callable[[str, dict[str, Any]], Awaitable[None]]
    ) -> None:
        """为事件主题订阅异步处理器。

        Args:
            topic: 要订阅的事件主题。
            handler: 接收主题和事件数据的异步回调。

        Returns:
            无返回值。
        """
        ...

    def resolve_capability(
        self, capability: str, domain: str | None = None
    ) -> CapabilityProxy | None:
        """按名称和可选域解析能力。

        Args:
            capability: 要解析的能力名称。
            domain: 可选搜索域；省略时搜索所有域。

        Returns:
            匹配的代理；没有可用能力时返回 ``None``。
        """
        ...


class BasePlugin:
    """插件生命周期实现的基类。

    子类应重写生命周期钩子，而不是直接访问宿主内部实现。
    """

    async def on_enable(self, ctx: PluginContext) -> None:
        """插件启用时调用。

        Args:
            ctx: 宿主提供的插件上下文。

        Returns:
            无返回值。
        """

    async def on_disable(self) -> None:
        """释放插件启用期间获取的资源。

        Returns:
            无返回值。
        """

    async def on_shutdown(self) -> None:
        """插件进程退出前执行最终清理。

        Returns:
            无返回值。
        """

    async def on_config_change(self, new_config: dict[str, Any]) -> None:
        """插件配置重新加载时调用。

        Args:
            new_config: 更新后的配置值。

        Returns:
            无返回值。
        """
