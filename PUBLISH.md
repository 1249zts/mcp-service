# ai_mcp_service 发布与分享模板

本文件给你一套可以直接复制执行的发布流程，让别人能拉仓库后直接在主程序里用 3~5 行代码调用服务。

## 一、发布前准备
- 仓库里已包含源码三方实现目录：`vendor_sources/`
- 需包含：
  - `README.md`（包含 `.env` 与主程序接入示例）
  - `requirements.txt`
  - `pyproject.toml`
  - `.gitignore`
  - 接口文件：`mcp_service/__init__.py`、`mcp_service/integration.py`
- 建议新增 `LICENSE`（如 MIT）和 `.env.example`

## 二、初始化 Git 仓库（首次）

```bash
git init
git add .
git commit -m "chore: init ai_mcp_service module"
git branch -M main
git remote add origin https://github.com/<你的组织或用户名>/<仓库名>.git
git push -u origin main
```

## 三、发版（版本号）
1. 修改 `pyproject.toml` 里的版本号：
   - [project] -> version = "x.y.z"

2. 打 tag 并推送：
```bash
git add .
git commit -m "chore: release v0.x.x"
git tag -a v0.x.x -m "release v0.x.x"
git push origin main
git push origin v0.x.x
```

## 四、给别人使用（最简说明）
- 拉代码并安装：
```bash
git clone https://github.com/<你的组织或用户名>/<仓库名>.git
cd <仓库名>
python -m pip install -r requirements.txt
```

- 或者直接按版本安装：
```bash
pip install git+https://github.com/<你的组织或用户名>/<仓库名>.git@v0.x.x
```

## 五、主程序直接调用样例（别人可直接复制）
```python
from mcp_service import MCPServiceManager

with MCPServiceManager(
    env_file=".env",
    backends=["postgres", "clickhouse", "mysql"],   # 也可只写 ["postgres"]
):
    # 你的主程序逻辑
    ...
```

说明：
- 该 `with` 块进入时，服务自动启动；
- 块结束或主程序退出时，服务自动关闭。

## 六、Release 说明建议（GitHub Releases）
建议每次发版创建 Release：
- 标题：`v0.x.x`
- 描述：列出新增数据库后端/修复项/注意事项
- 可选：附上 `.env` 示例和快速启动命令

## 七、常见问题
- 依赖未装齐：请先 `python -m pip install -r requirements.txt`
- 启动前 `.env` 未准备：确认 `.env` 与项目根目录同级或显式传 `env_file` 路径
- 服务未启动：确认 `MCP_SERVICE_SKIP_MISSING=false` 时，后端必填环境变量都已配置

