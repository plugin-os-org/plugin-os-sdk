"""
@file ctx.py
@brief 定义了SDK向插件段暴露的协议接口.
@details
- 包含插件上下文、能力代理、存储代理、日志代理、文件系统代理和网络代理等协议定义，以及插件基类.
- CapabilityProxy 插件访问宿主/外部能力的协议, 通过它可以调用宿主/外部能力方法.
- StorageFacade 插件访问宿主存储能力的代理对象, 通过它可以进行键值存储操作.
- LoggerFacade 插件访问宿主日志能力的代理对象, 通过它可以记录不同级别的日志.
- FsFacade 插件访问宿主文件系统能力的代理对象, 通过它可以进行文件读写操作.
- NetFacade 插件访问宿主网络能力的代理对象, 通过它可以发起 HTTP 请求.
- PluginContext 插件在 on_enable 时拿到的上下文, 包含插件ID、配置、服务获取、能力调用、事件发布订阅等方法.
- BasePlugin 插件基类, 子类实现生命周期钩子，不直接操作宿主内部对象. 包含 on_enable、on_disable、on_shutdown 和 on_config_change 等方法.
```
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CapabilityProxy(Protocol):
    """插件访问宿主/外部能力的协议, 通过它可以调用宿主/外部能力方法.

    Functions:
        call 调用宿主/外部能力方法.
    """

    async def call(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        """调用宿主/外部能力方法.

        Args:
            method (str): 能力名称
            params (dict[str, Any] | None, optional): 传递的参数. Defaults to None.
            timeout (float | None, optional): 超时时间(s). Defaults to None.

        Returns:
            Any: 返回结果
        """
        ...


@runtime_checkable
class StorageFacade(Protocol):
    """插件访问宿主存储能力的代理对象, 通过它可以进行键值存储操作.

    Functions:
        get: 获取存储的值.
        get_many: 大批量获取存储的值.
        set: 设置存储的值.
        get_many: 大批量设置存储的值.
        list: 列出存储的键.
        delete: 删除存储的键.
    """

    async def get(self, key: str) -> Any | None:
        """获取存储的值.

        Args:
            key (str): 查询的键名称

        Returns:
            Any | None: 返回的值，若对应值不存在则返回 None
        """
        ...

    async def get_many(self, keys: list[str]) -> dict[str, Any]:
        """大批量获取存储的值 (默认上限为 1k).

        Args:
            keys (list[str]): 由查询的键名称构成的列表

        Returns:
            dict[str, Any]: 返回的值的字典，若对应键不存在则对应值返回 None
        """
        ...

    async def set(
        self, key: str, value: Any, idempotency_key: str | None = None
    ) -> None:
        """设置存储的值.

        Args:
            key (str): 需设置的键名称（不存在则新建）
            value (Any): 要储存的值
            idempotency_key (str | None, optional): 对应的幂等键名称. Defaults to None.
        """
        ...

    async def set_many(self, items: dict[str, Any]) -> None:
        """大批量设置存储的值.

        Args:
            items (dict[str, Any]): 需设置的键值对字典
        """
        ...

    async def list(self, prefix: str) -> list[str]:
        """列出存储的键.

        Args:
            prefix (str): 需要匹配的前缀

        Returns:
            list[str]: 列出来的键列表
        """
        ...

    async def delete(self, key: str) -> None:
        """删除存储的键.

        Args:
            key (str): 需要删除的键的名称
        """
        ...


@runtime_checkable
class LoggerFacade(Protocol):
    """插件访问宿主日志能力的代理对象, 通过它可以记录不同级别的日志.

    Functions:
        debug 记录DEBUG级别日志.
        info 记录INFO级别日志.
        warning 记录WARNING级别日志.
        error 记录ERROR级别日志.
    """

    def debug(self, message: str, extra: Any | None = None) -> None:
        """记录DEBUG级别日志.

        Args:
            message (str): 消息文本
            extra (Any | None, optional): 需要携带的额外信息对象. Defaults to None.
        """
        ...

    def info(self, message: str, extra: Any | None = None) -> None:
        """记录INFO级别日志.

        Args:
            message (str): 消息文本
            extra (Any | None, optional): 需要携带的额外信息对象. Defaults to None.
        """
        ...

    def warning(self, message: str, extra: Any | None = None) -> None:
        """记录WARNING级别日志.

        Args:
            message (str): 消息文本
            extra (Any | None, optional): 需要携带的额外信息对象. Defaults to None.
        """
        ...

    def error(self, message: str, extra: Any | None = None) -> None:
        """记录ERROR级别日志.

        Args:
            message (str): 消息文本
            extra (Any | None, optional): 需要携带的额外信息对象. Defaults to None.
        """
        ...


@runtime_checkable
class FsFacade(Protocol):
    """插件访问宿主文件系统能力的代理对象, 通过它可以进行文件读写操作.

    Functions:
        read 读取指定文件，返回字节对象
        write 写入数据到指定文件
    """

    def read(self, path: str) -> bytes:
        """读取指定文件，返回字节对象.

        Args:
            path (str): 文件路径

        Returns:
            bytes: 文件内容
        """
        ...

    def write(self, path: str, data: bytes) -> None:
        """写入数据到指定文件.

        Args:
            path (str): 文件路径
            data (bytes): 要写入的数据
            bytes: 写入的字节
        """
        ...


@runtime_checkable
class NetFacade(Protocol):
    """插件访问宿主网络能力的代理对象, 通过它可以发起 HTTP 请求.

    Functions:
        request 发起 HTTP 请求，返回响应字典
    """

    async def request(
        self,
        url: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | None = None,
    ) -> dict[str, Any]:
        """发起 HTTP 请求，返回响应字典.

        Args:
            url (str): 请求的 URL
            method (str, optional): 请求方法. Defaults to "GET".
            headers (dict[str, str] | None, optional): 请求头. Defaults to None.
            body (str | None, optional): 请求体. Defaults to None.

        Returns:
            dict[str, Any]: 响应字典
        """
        ...


class PluginContext(Protocol):
    """插件在 on_enable 时拿到的上下文.

    Attributes:
        plugin_id (str): 插件 ID
        config (dict[str, Any]): 插件配置字典

    Functions:
        get_service 获取 Internal 服务代理（如 'logger', 'storage', 'metrics'）.
        call 调用宿主/外部能力方法.
        emit 发布事件到宿主/外部能力.
        subscribe 订阅宿主/外部能力事件.
        resolve_capability 解析能力名称，返回对应的 CapabilityProxy 或 None.

    """

    plugin_id: str
    config: dict[str, Any]

    def get_service(self, name: str) -> Any | None:
        """获取 Internal 服务代理（如 'logger', 'storage', 'metrics'）.

        Args:
            name (str): 服务名称

        Returns:
            Any | None: 服务代理对象或 None
        """
        ...

    async def call(
        self,
        target: str,
        method: str,
        params: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> Any:
        """调用宿主/外部能力方法.

        Args:
            target (str): 目标插件/宿主能力
            method (str): 能力名称
            params (dict[str, Any] | None, optional): 请求参数. Defaults to None.
            timeout (float, optional): 超时时间. Defaults to 30.0.

        Returns:
            Any: 响应数据
        """
        ...

    async def emit(self, topic: str, payload: dict[str, Any]) -> None:
        """发布事件到宿主/外部能力.

        Args:
            topic (str): 事件主题
            payload (dict[str, Any]): 事件负载
        """
        ...

    async def subscribe(
        self, topic: str, handler: Callable[[str, dict[str, Any]], Awaitable[None]]
    ) -> None:
        """订阅宿主/外部能力事件.

        Args:
            topic (str): 事件主题
            handler (Callable[[str, dict[str, Any]], Awaitable[None]]): 事件处理回调函数
        """
        ...

    def resolve_capability(
        self, capability: str, domain: str | None = None
    ) -> CapabilityProxy | None:
        """解析能力名称，返回对应的 CapabilityProxy 或 None.

        Args:
            capability (str): 能力名称
            domain (str | None, optional): 负责该能力的插件名称，空则自动检索. Defaults to None.

        Returns:
            CapabilityProxy | None: 对应的能力代理对象或 None
        """
        ...


class BasePlugin:
    """插件基类.子类实现生命周期钩子，不直接操作宿主内部对象.

    Functions:
        on_enable 插件被启用时触发，获取 PluginContext 对象.
        on_disable 插件被禁用时触发，释放 on_enable 中获取的资源.
        on_shutdown 子进程退出前的最后清理.
        on_config_change 配置热重载时触发（需配合 LifecycleManager 的控制面指令）.
    """

    async def on_enable(self, ctx: PluginContext) -> None:
        """插件被启用时触发，获取 PluginContext 对象.

        Args:
            ctx (PluginContext): 插件上下文对象
        """

    async def on_disable(self) -> None:
        """释放 on_enable 中获取的资源."""

    async def on_shutdown(self) -> None:
        """子进程退出前的最后清理."""

    async def on_config_change(self, new_config: dict[str, Any]) -> None:
        """配置热重载时触发（需配合 LifecycleManager 的控制面指令）.

        Args:
            new_config (dict[str, Any]): 新的配置字典
        """
