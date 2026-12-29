# FormWeave 与 Autodesk Inventor

使用 Windows 上的 Inventor Professional 2027.1 进行验证。插件通过本机 COM 与 Inventor 通信，按当前用户权限运行。无需在 Inventor 中额外安装加载项。FormWeave 与原 FormFusion 可以分别使用。

## 安装与首次运行

在 FormWeave 根目录运行以下命令。脚本会同步 Python 环境、生成当前机器的 MCP 配置并检查连接，保留已有客户端设置。

```powershell
.\scripts\setup-inventor.ps1
```

将生成的 `artifacts/formweave.mcp.json` 中的服务条目添加到目标客户端。也可以用 `uv --directory C:/Projects/FormWeave run --locked --extra inventor formweave` 启动 stdio 服务。请将示例目录替换为仓库的实际绝对路径。默认使用 Inventor 当前项目的标准模板。可用 `FORMWEAVE_INVENTOR_TEMPLATE` 指定自定义 IPT 模板的绝对路径。

首次调用可以直接给 AI 这段指令。

> 使用 FormWeave 的 inventor 插件，读取 mounting-plate 示例并预检。新建四孔板，检查实际孔心距、厚度和体积。只将 plate_length 改为 160 mm，复测后恢复到 120 mm。不要改动其他已打开的文件。

## 操作方式

| 任务 | MCP 入口 |
| --- | --- |
| 连接已打开的零件 | 先调用 cad_status，使用当前显示名作为 cad_attach 的 expected_name。核对返回的文档和模型状态。 |
| 新建零件或装配 | cad_build 接收完整 design。cad_new 只建空白文档，后续可调用 cad_apply 或 assembly_place.insert。 |
| 原生建模 | cad_validate 预检整份设计。用 cad_apply 向活动零件追加独立步骤，步骤名和参数名应与先前批次区分。 |
| 读回和改参 | cad_inspect、cad_update 需要指定 target 和服务返回的 document_id。更新使用参数声明的单位。依赖其他参数的表达式需修改其上游输入。 |
| 使用插件功能 | cad_capabilities 查询接口。cad_extension 按 operation 名称和 params 字典调用。数字索引从 1 开始，拓扑改变后重新查询。 |
| 装配检查 | 读取 examples/assembly.json。用 bom.list 核对物料，motion_sweep.run 在指定位置检查干涉并恢复。 |
| 保存与重开 | 新零件使用 save_part，装配使用 save_assembly。指定尚不存在的绝对路径，IAM 与关联的 IPT 需要放在一起。cad_reopen 需要原始设计定义，cad_import 能直接打开已有文件。 |
| 工程复核 | cad_engineering 处理离线计算，cad_recipe 生成骨架和圆料设计。cad_robustness 在新文档改参、复测并恢复。 |
| 长任务 | cad_submit 返回 task_id 与控制令牌。cad_task 支持查询、取消和令牌轮换。取消在原生操作之间生效。会话结束后任务记录不保留。 |

例如，使用以下调用参数获取旋转关节三个位置的干涉结果。请替换实际会话标识。

```json
{
  "target": "inventor",
  "document_id": "<cad_build 返回的文档标识>",
  "operation": "motion_sweep.run",
  "params": {"joint": "Pivot", "values": [0, 35, 90], "occurrences": ["Base", "Rotor"]}
}
```

## 实测结果

- [七组基础零件与装配](inventor-evidence/report.json)覆盖安装板、法兰、阶梯轴、双向矩形阵列和三种布尔运算。四孔板、法兰、轴、阵列合计 18 次改参和恢复。板长 120 → 160 → 120 mm，横向孔距 100 → 140 → 100 mm。两个边长 10 mm 的立方体沿 X 轴错开 5 mm，三种布尔体积是 1500、500、500 mm³。
- [上游 8 份原始设计](inventor-evidence/original-examples.json)均在 Inventor 中完成建模。零件健康和完全约束分开报告。状态码 11778 表示特征已更新，51713 表示完全约束，51714 表示仍有自由度。部分原始示例使用坐标草图，不能据此声称每个草图均已完全约束。
- 旋转装配保存为 IAM 并引用两个 IPT，关闭重开后仍读到 Base 和 Rotor 各一件。0°、35°、90° 三次采样均未检测到干涉，并成功恢复。双关节联动另测了 2∶1 传动，主动轴转 30°，从动轴转 −15°。
- [工程流程](inventor-evidence/workflow-report.json)覆盖参数快照、比较、受控撤销与重做、工艺检查、几何选择、质量属性、稳健性测试和后台圆料任务。材料为模板默认值，只用于验证读取链路。
- [扩展操作](inventor-evidence/extensions.json)与[草图、特征及关节](inventor-evidence/geometry.json)采用新建测试文档。测试包含实际调用与取值断言，部分操作仅检查能否正常调用并返回可序列化结果。不同软件版本、模板、材料库和任意输入组合未逐一覆盖。
- 四孔板 STEP 重新导入后体积约 75723.540 mm³。STL 边界为 120 × 80 × 8 mm。3MF 来自 Inventor 细分网格。IGES、SAT、DXF 与 PNG 已验证写出。

## 迁移范围与限制

[逐项对照表](inventor-migration.md)按 FormFusion e74b4f0 的 208 个动作列出新入口。在 MCP 中也可使用 cad_migration 按关键词检索。映射表示功能对应关系，调用方仍需使用 FormWeave 的参数结构。原项目的 fusion_* 工具名不直接注册到 FormWeave。

- Fusion 的 Hub、原生 MCP 调用和 F3D 写出共 7 项没有 Inventor 直接对应接口。项目和版本操作使用本机 IPJ、文件系统与 OldVersions。跨软件几何交接可使用 STEP，原生特征历史保留在 IPT、IAM 文件中。
- 原地缩放改为按比例派生已有 IPT。螺纹使用 Inventor 原生标注。关节示例要求选出唯一的圆边，销槽关节及任意自由形体的自动配合未实现。装配文件重开后，独立源件参数通过相应 IPT 编辑。
- 只对当前服务登记的文档执行操作。写入中断、文档切换或结果不明时先回读。新建批次可能保留已创建的部分模型，不能当作全部回滚。仅对本会话记录的原生改参事务开放 undo 和 redo。
- 这里记录的采样、几何检查和工艺筛查不能替代连续运动分析、承载试验和制造认证。

## 复测

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/verify_inventor.py
.\.venv\Scripts\python.exe scripts/verify_inventor_workflows.py
.\.venv\Scripts\python.exe scripts/verify_inventor_extensions.py
.\.venv\Scripts\python.exe scripts/verify_inventor_geometry.py
```

后四个脚本会在本机 Inventor 新建并切换测试文档。请在空闲会话中运行。测试产物放在 artifacts/inventor 下新建的目录，输出路径不会覆盖之前的样例。
