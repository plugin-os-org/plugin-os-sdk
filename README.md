# Plugin OS SDK

**契约中心 (Contract Layer) —— 所有插件与宿主的基础依赖。**

本仓库定义了 Plugin OS 的插件规范、上下文接口 (Protocol)、Manifest 模型以及安全审计所需的强类型基类。无论开发 Core 插件、Sub 插件还是 Internal 模块，都必须依赖此 SDK。

## 核心能力

- **Manifest Schema**：Pydantic v2 实现的强校验（基于 PEP 440 版本约束，禁止非法 ID 与循环依赖）。
- **PluginContext 协议**：插件与宿主交互的唯一通道（支持 `get_service`、`call`、`emit`、`resolve_capability`）。
- **LogExtra 强类型**：内置敏感词过滤的审计扩展。
- **权限异常**：标准化沙箱越权异常 `PluginPermissionError`。

## 安装

```bash
uv add plugin-os-sdk
```

*(注：内源环境请从 GitHub 使用 `git tag` 安装)*

## 开发者手册

关于如何编写符合规范的 `plugin.toml` 以及生命周期钩子，请阅读 [developer_guide.md](./developer_guide.md)。

## 版本兼容性

- Python: `>=3.11,<3.13`
- 宿主 (`plugin-os-manager`) 版本：`>=1.0.0`
