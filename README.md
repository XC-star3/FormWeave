# FormWeave · 形织

[简体中文](#简体中文) · [English](#english) · [AGPL-3.0](LICENSE)

## 简体中文

FormWeave 是一个本地 MCP 服务，让 AI 助手用同一份设计定义在 Autodesk Inventor、SOLIDWORKS 和 Autodesk Fusion 中创建可编辑的原生模型。每个模型都能独立改参。修改其中一个文件，其他文件和原始设计定义保持不变。

无需启动 CAD，就能查询工程资料、计算传动参数、检查尺寸依赖和评估 CNC 加工或 FDM 打印风险。

### 从一块四孔板开始

将[安装板](examples/mounting-plate.json)从 120 mm 加长到 160 mm，同时把孔心到两端的距离固定在 10 mm。重建后，横向孔距应从 100 mm 变为 140 mm。FormWeave 读取实际孔位，检查模型是否保留了这个尺寸关系。

<img src="docs/inventor-evidence/mounting-plate.png" alt="Inventor 中带四个通孔和圆角的安装板 / Four-hole mounting plate with rounded corners in Inventor" width="560">

### 选择 CAD 插件

| 目标 | 连接方式 | 已验证范围 |
| --- | --- | --- |
| `inventor` | Windows COM | Inventor Professional 2027.1 上完成 [8 个原始示例](docs/inventor-evidence/original-examples.json)，包括零件、装配、关节运动、干涉检查和物料清单。另有[导出与复测记录](docs/inventor.md)。 |
| `solidworks` | Windows COM | SOLIDWORKS 2026 SP02.1 上完成 [7 个单配置零件](docs/solidworks.md)及 18 次改参和恢复，覆盖旋转、阵列、圆角、倒角和布尔运算。 |
| `fusion` | 本机 [FusionDesignBridge](addin/FusionDesignBridge) | Fusion 2707.1.38 与 Bridge 0.8.1 上验证了四孔板建模、改参、几何回读和恢复。 |

FormWeave 迁移了 [FormFusion](https://github.com/XC-star3/FormFusion) 的工程知识。查阅 [208 项操作对照表](docs/inventor-migration.md)或调用 `cad_migration` 可查看 Inventor 对应入口和限制。Fusion Hub、F3D 写出及 Fusion 原生 MCP 接口共 7 项没有直接对应功能。项目与版本查询使用 Inventor 本地数据。

### 快速安装

准备 Python 3.12 或更高版本和 [uv](https://docs.astral.sh/uv/)。实机建模需要安装并授权相应的 CAD 软件。在 Windows PowerShell 中运行以下命令。

```powershell
git clone https://github.com/XC-star3/FormWeave.git
cd FormWeave
uv sync --locked --all-extras
.\.venv\Scripts\formweave.exe --doctor
```

也可以只安装一个插件，执行 `.\scripts\setup-inventor.ps1` 或 `.\scripts\setup-solidworks.ps1`。脚本会生成 `artifacts/formweave.mcp.json`。仅使用离线工具或 Fusion 时，运行 `uv sync --locked` 即可安装 Python 依赖。

- **Inventor** 使用当前项目的默认 IPT 模板。可用 `FORMWEAVE_INVENTOR_TEMPLATE` 指定模板绝对路径。
- **SOLIDWORKS** 优先使用 `FORMWEAVE_SW_TEMPLATE` 指向的 `.prtdot`，其次使用软件默认模板。如果两者都未设置，只有在对应版本的 ProgramData 模板目录顶层恰好有一个零件模板时才会自动选择。
- **Fusion** 需先按 [FormFusion 安装说明](https://github.com/XC-star3/FormFusion#readme)配置并启用兼容的 FusionDesignBridge。FormWeave 直接读取本机的 `~/.fusion-design/bridge.json`，无需额外启动 FormFusion MCP 服务。请勿分享此文件。

`--doctor` 只检查连接，不启动 CAD。未运行的软件可能显示未连接。打开目标软件后再次检查。

### 接入 MCP 客户端

可直接使用安装脚本生成的配置，或将以下条目合并到客户端的 stdio 配置中。请将示例路径换成本机仓库的绝对路径。

```json
{
  "mcpServers": {
    "formweave": {
      "command": "C:/Projects/FormWeave/.venv/Scripts/formweave.exe",
      "args": []
    }
  }
}
```

可以让 AI 助手执行下面的任务，或把目标软件替换为 SOLIDWORKS 或 Fusion。

> 在 Inventor 中用 `mounting-plate` 示例新建零件。先预检设计，再将 `plate_length` 从 120 mm 改为 160 mm。读取四个孔心的位置，确认横向孔距为 140 mm，然后恢复板长。保留未保存的零件。

| 任务 | MCP 工具 |
| --- | --- |
| 查询知识、计算和生成示例 | `cad_knowledge`、`cad_engineering`、`cad_example`、`cad_recipe` |
| 查询连接、插件能力和迁移范围 | `cad_status`、`cad_capabilities`、`cad_migration` |
| 预检、建模、检查、改参和稳健性测试 | `cad_validate`、`cad_build`、`cad_inspect`、`cad_update`、`cad_robustness` |
| 使用已有文件或专属操作 | `cad_reopen`、`cad_extension` |
| 操作 Inventor 文档 | `cad_new`、`cad_attach`、`cad_import`、`cad_activate`、`cad_apply` |
| 提交和管理后台任务 | `cad_submit`、`cad_task` |

修改时同时指定 `target` 和当前会话返回的 `document_id`。新建模型默认不保存。若操作中断或超时，先检查活动文档和已经生成的特征，再决定是否重试。

### 开发与验证

```powershell
uv run --locked --all-extras pytest -q
uv run --locked --all-extras ruff check src scripts tests
uv build --wheel
```

实机脚本会新建零件并切换活动文档，请在空闲会话中运行。示例和报告写入 `artifacts/`。

```powershell
.\.venv\Scripts\python.exe scripts/verify_inventor.py
.\.venv\Scripts\python.exe scripts/verify_solidworks.py
```

[工程设计 Skill](skills/cad-design/SKILL.md) · [知识迁移清单](docs/migration.md) · [插件开发](docs/plugins.md) · [设计格式](schemas/design.schema.json) · [来源与许可说明](NOTICE.md)

## English

[简体中文](#简体中文) · [AGPL-3.0](LICENSE)

FormWeave is a local Model Context Protocol (MCP) server. It lets an AI assistant turn one design definition into editable native models in Autodesk Inventor, SOLIDWORKS, and Autodesk Fusion. Each model keeps its own parameters. Editing one file leaves the other files and the original design definition unchanged.

You can search engineering references, calculate transmission ratios, check parameter dependencies, and review CNC or FDM manufacturing risks without opening a CAD application.

### Start with a four-hole plate

Lengthen the [mounting plate](examples/mounting-plate.json) from 120 mm to 160 mm while keeping the hole centers 10 mm from each end. The horizontal hole spacing should increase from 100 mm to 140 mm. FormWeave reads the hole positions after the rebuild to verify that the model preserved this relationship.

[View the plate in Inventor](docs/inventor-evidence/mounting-plate.png)

### Choose a CAD adapter

| Target | Connection | Desktop verification |
| --- | --- | --- |
| `inventor` | Windows COM | Inventor Professional 2027.1 built [all eight original examples](docs/inventor-evidence/original-examples.json). Checks covered parts, assemblies, joint motion, interference, and bills of materials. See the [Inventor report](docs/inventor.md). |
| `solidworks` | Windows COM | SOLIDWORKS 2026 SP02.1 built [seven single-configuration parts](docs/solidworks.md) with 18 parameter changes and restorations. Tests covered revolves, patterns, fillets, chamfers, and Boolean operations. |
| `fusion` | Local [FusionDesignBridge](addin/FusionDesignBridge) | Fusion 2707.1.38 with Bridge 0.8.1 built the four-hole plate, changed its length, measured the result, and restored the original dimensions. |

FormWeave adapts engineering knowledge from [FormFusion](https://github.com/XC-star3/FormFusion). The [208-operation migration table](docs/inventor-migration.md) and `cad_migration` describe each Inventor equivalent and its limits. Seven Fusion-specific operations have no direct equivalent. These cover Fusion Hubs, F3D export, and the native Fusion MCP interface. Project and version queries use local Inventor data.

### Install on Windows

Install Python 3.12 or later and [uv](https://docs.astral.sh/uv/). To build native models, install and license the target CAD application. Run these commands in PowerShell.

```powershell
git clone https://github.com/XC-star3/FormWeave.git
cd FormWeave
uv sync --locked --all-extras
.\.venv\Scripts\formweave.exe --doctor
```

For a single Windows adapter, run `.\scripts\setup-inventor.ps1` or `.\scripts\setup-solidworks.ps1`. Each script generates `artifacts/formweave.mcp.json`. For offline tools or Fusion alone, install the Python dependencies with `uv sync --locked`.

- **Inventor** uses the current project's default IPT template. Set `FORMWEAVE_INVENTOR_TEMPLATE` to an absolute path to override it.
- **SOLIDWORKS** checks `FORMWEAVE_SW_TEMPLATE` for a `.prtdot` file, then checks the application's default template. If neither is set, it uses the version-specific ProgramData templates directory only when there is exactly one top-level part template.
- **Fusion** requires a compatible FusionDesignBridge. Follow the [FormFusion setup instructions](https://github.com/XC-star3/FormFusion#readme) to configure and enable it. FormWeave reads the local `~/.fusion-design/bridge.json` file directly. Keep this file private. The separate FormFusion MCP server can stay offline.

`--doctor` checks connections without starting CAD. If the target is disconnected, open the application and run the check again.

### Connect an MCP client

Use the configuration generated by a setup script, or merge the following entry into your client's stdio configuration. Replace the example path with the absolute path to your checkout.

```json
{
  "mcpServers": {
    "formweave": {
      "command": "C:/Projects/FormWeave/.venv/Scripts/formweave.exe",
      "args": []
    }
  }
}
```

Try this prompt with Inventor, or substitute SOLIDWORKS or Fusion.

> Validate the `mounting-plate` example and build it as a new Inventor part. Change `plate_length` from 120 mm to 160 mm. Read the four hole centers, verify that the horizontal spacing is 140 mm, and restore the original length. Leave the part unsaved.

| Task | MCP tools |
| --- | --- |
| Look up guidance, run calculations, and prepare examples | `cad_knowledge`, `cad_engineering`, `cad_example`, `cad_recipe` |
| Check connections, adapter capabilities, and migration coverage | `cad_status`, `cad_capabilities`, `cad_migration` |
| Validate, build, inspect, edit, and test parameter changes | `cad_validate`, `cad_build`, `cad_inspect`, `cad_update`, `cad_robustness` |
| Reopen files or call adapter-specific operations | `cad_reopen`, `cad_extension` |
| Work with Inventor documents | `cad_new`, `cad_attach`, `cad_import`, `cad_activate`, `cad_apply` |
| Submit and manage background work | `cad_submit`, `cad_task` |

For edits, pass both `target` and the `document_id` returned by the current session. New models remain unsaved by default. If a write times out or stops partway through, inspect the active document and existing features before retrying.

### Develop and verify

```powershell
uv run --locked --all-extras pytest -q
uv run --locked --all-extras ruff check src scripts tests
uv build --wheel
```

Run desktop checks in an idle CAD session. The scripts create test parts, switch the active document, and write models and reports under `artifacts/`.

```powershell
.\.venv\Scripts\python.exe scripts/verify_inventor.py
.\.venv\Scripts\python.exe scripts/verify_solidworks.py
```

[Engineering Skill](skills/cad-design/SKILL.md) · [Knowledge migration](docs/migration.md) · [Adapter development](docs/plugins.md) · [Design schema](schemas/design.schema.json) · [Attribution and license notes](NOTICE.md)

FormWeave is licensed under [AGPL-3.0](LICENSE). The linked engineering guides and detailed test reports are primarily in Chinese.
