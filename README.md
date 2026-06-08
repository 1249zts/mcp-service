# ai_mcp_service

这是一个可复用的 MCP 服务模块，已内置三套官方源码实现：
- PostgreSQL：`postgres-mcp`
- ClickHouse：`mcp-clickhouse`
- MySQL：`mysql_mcp_server`

本项目通过 `vendor_sources/*` 引入源码，并提供统一启动入口与主程序生命周期管理（启动/停止/跟随主进程）。

## 目录说明
- `mcp_service/`：模块主代码（启动器/入口）
  - `bootstrap/`：每个数据库的源码入口桥接器
  - `launcher.py`：子进程生命周期管理
  - `server.py`：统一 CLI 参数与启动路由（`python -m mcp_service`）
- `vendor_sources/`：三方源码源码目录（克隆时生成）
- `requirements.txt`：可运行依赖
- `.env.example`：配置示例
- `main_bootstrap_example.py`：主程序联动示例
- `README.md`：本说明文档

## 一、克隆后直接可用

```bash
git clone <your-repo-url>
cd ai_mcp_service
python -m pip install -r requirements.txt
```

### 配置
复制 `.env.example` 为 `.env` 后填写凭据：

```ini
MCP_SERVICE_BACKENDS=postgres,clickhouse,mysql
MCP_SERVICE_SKIP_MISSING=true

DATABASE_URI=postgresql://postgres:password@127.0.0.1:5432/postgres
POSTGRES_ACCESS_MODE=restricted

CLICKHOUSE_ENABLED=true
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_USER=default
CLICKHOUSE_PASSWORD=your_password
CLICKHOUSE_MCP_SERVER_TRANSPORT=stdio

MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=mysql
```

### 启动

```bash
python -m mcp_service --backend postgres --backend clickhouse --backend mysql --postgres-access-mode restricted
```

## 二、在你的主程序里直接引入（推荐）

```python
from mcp_service import launch_mcp_service

with launch_mcp_service(
    env_file=".env",
    backends=["postgres", "clickhouse", "mysql"],
    postgres_args=["--access-mode", "restricted"],
):
    # 你的主逻辑
    pass
```

你也可以直接使用更短的两种接入方式（任选其一）：

```python
from mcp_service import MCPServiceManager

with MCPServiceManager(env_file=".env", backends=["postgres", "clickhouse", "mysql"]):
    # 主程序逻辑
    ...
```

```python
from mcp_service import run_with_mcp

def app_main():
    ...

run_with_mcp(app_main, env_file=".env")
```

这两种方式都具备：
- 主程序启动时自动起服务
- 代码块结束或程序退出时自动停掉服务
- 无需手写数据库连接器代码

## 三、可发布为模块（上传到 GitHub 后供他人直接使用）

### 1) 已有 pyproject
本项目已经可直接被 pip 安装：

```bash
pip install -e .
```

或者通过 Git 安装：

```bash
pip install git+https://github.com/<your-org>/<your-repo>.git
```

### 2) 运行安装后的可执行命令
- `python -m mcp_service`
- `mcp-service`

### 3) GitHub 仓库建议
- 保留 `vendor_sources` 目录（包含三套源码）
- 提供 `.env.example`
- 提供 `requirements.txt`
- 提供 `.gitignore`
- 打上 tag 发布（便于使用固定版本）

## 说明
- 当前实现是“源码桥接器”，不是二次重写数据库能力
- `MCP_SERVICE_SKIP_MISSING` 为 `true` 时，未配置完整的后端会自动跳过
- 后端可通过 `MCP_SERVICE_BACKENDS` 或 `launch_mcp_service(backends=[...])` 控制

## 四、如何发布给别人直接拉取

发布与共享流程见：[PUBLISH.md](/PUBLISH.md)
## Direct agent integration pattern

Use `started_backends()` to let the host decide tool routing safely.

```python
from mcp_service import MCPServiceManager

with MCPServiceManager(env_file=".env", backends=["postgres", "clickhouse", "mysql"], skip_if_missing=False) as svc:
    available = svc.started_backends()

    if "postgres" in available:
        # bind postgres tools only when running
        pass

    if "mysql" in available:
        # bind mysql tools only when running
        pass

    if "clickhouse" in available:
        # bind clickhouse tools only when running
        pass
```

Recommended production settings:

- set `skip_if_missing=false` so misconfiguration fails fast at startup
- set `MCP_SERVICE_READY_TIMEOUT` (for example `10`) for slower starts
- enable only required backends, for example `backends=["postgres"]`
