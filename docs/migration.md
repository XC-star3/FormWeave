# FormFusion 迁移对照

以 XC-star3/FormFusion 的 e74b4f0 为基准。通用 Skill 入口位于 [cad-design](../skills/cad-design/SKILL.md)。原文保留在 Fusion 插件知识区，原项目工具名只适用于上游环境。执行时查询当前插件能力。

## 工程模块

| cad_engineering 操作 | 输入和验证 |
| --- | --- |
| mechanics | items 数组。齿轮、链、同步带、丝杠、截面及质量对比。 |
| dfm | process 选择 cnc 或 fdm，features 描述孔、腔、壁厚、配合或试片。 |
| design_plan、design_intent | 分别按零件列表和零件数量评估装配层级、采购边界与复用策略。 |
| dependency_graph、design_audit | 用 parameters 检查顺序和循环，按 job 分析归属及建模顺序。 |
| skeleton、assembly_constraint | 按 parameters 与 spans 生成基准方案。按 first、second 和 constraints 规划装配约束。 |
| motion_sweep、robustness_test | 检查 values 与运动上下限，按 job 和 cases 预检尺寸扰动。 |
| acceptance | rows 数组逐条记录证据，功能、结构、DFM、DFA、运动、性能和 CAD 分组验收。 |

## 参考文档

| 上游文件 | 通用资料 | 软件原文 |
| --- | --- | --- |
| 3d-printing.md | [FDM 零件与试片](../skills/cad-design/references/3d-printing.md) | [Fusion](../skills/cad-design/plugins/fusion/references/3d-printing.md) |
| assembly-relationships.md | [按自由度建立装配关系](../skills/cad-design/references/assembly-relationships.md) | [Fusion](../skills/cad-design/plugins/fusion/references/assembly-relationships.md) |
| assembly.md | [组件与装配](../skills/cad-design/references/assembly.md) | [Fusion](../skills/cad-design/plugins/fusion/references/assembly.md) |
| design-architecture.md | [先划分零件，再选设计类型](../skills/cad-design/references/design-architecture.md) | [Fusion](../skills/cad-design/plugins/fusion/references/design-architecture.md) |
| design-intent.md | [设计意图与文档](../skills/cad-design/references/design-intent.md) | [Fusion](../skills/cad-design/plugins/fusion/references/design-intent.md) |
| design-robustness.md | [用改参验证设计意图](../skills/cad-design/references/design-robustness.md) | [Fusion](../skills/cad-design/plugins/fusion/references/design-robustness.md) |
| desktop-data.md | [文档与文件](../skills/cad-design/references/desktop-data.md) | [Fusion](../skills/cad-design/plugins/fusion/references/desktop-data.md) |
| distributed-assembly.md | [分布式装配与物料核对](../skills/cad-design/references/distributed-assembly.md) | [Fusion](../skills/cad-design/plugins/fusion/references/distributed-assembly.md) |
| engineering-workflow.md | [工程装配交付与验收](../skills/cad-design/references/engineering-workflow.md) | [Fusion](../skills/cad-design/plugins/fusion/references/engineering-workflow.md) |
| error-recovery.md | [恢复流程](../skills/cad-design/references/error-recovery.md) | [Fusion](../skills/cad-design/plugins/fusion/references/error-recovery.md) |
| fusion-api.md | [单位与插件接口](../skills/cad-design/references/fusion-api.md) | [Fusion](../skills/cad-design/plugins/fusion/references/fusion-api.md) |
| interoperability.md | [跨软件建模与交接](../skills/cad-design/references/interoperability.md) | [Fusion](../skills/cad-design/plugins/fusion/references/interoperability.md) |
| lightweighting.md | [按传力路径减重](../skills/cad-design/references/lightweighting.md) | [Fusion](../skills/cad-design/plugins/fusion/references/lightweighting.md) |
| manufacturing.md | [CNC 可制造性评审](../skills/cad-design/references/manufacturing.md) | [Fusion](../skills/cad-design/plugins/fusion/references/manufacturing.md) |
| materials.md | [材料和外观](../skills/cad-design/references/materials.md) | [Fusion](../skills/cad-design/plugins/fusion/references/materials.md) |
| mechanical-design.md | [机械零件](../skills/cad-design/references/mechanical-design.md) | [Fusion](../skills/cad-design/plugins/fusion/references/mechanical-design.md) |
| model-validation.md | [验收与复核](../skills/cad-design/references/model-validation.md) | [Fusion](../skills/cad-design/plugins/fusion/references/model-validation.md) |
| parametric-design.md | [驱动参数](../skills/cad-design/references/parametric-design.md) | [Fusion](../skills/cad-design/plugins/fusion/references/parametric-design.md) |
| resilient-modeling.md | [抗变更建模顺序](../skills/cad-design/references/resilient-modeling.md) | [Fusion](../skills/cad-design/plugins/fusion/references/resilient-modeling.md) |
| skeleton-modeling.md | [骨架与参数传递](../skills/cad-design/references/skeleton-modeling.md) | [Fusion](../skills/cad-design/plugins/fusion/references/skeleton-modeling.md) |
| sketch-constraints.md | [草图约束](../skills/cad-design/references/sketch-constraints.md) | [Fusion](../skills/cad-design/plugins/fusion/references/sketch-constraints.md) |
| solid-modeling.md | [实体特征](../skills/cad-design/references/solid-modeling.md) | [Fusion](../skills/cad-design/plugins/fusion/references/solid-modeling.md) |
| structural-design.md | [从功能到结构方案](../skills/cad-design/references/structural-design.md) | [Fusion](../skills/cad-design/plugins/fusion/references/structural-design.md) |
| surface-modeling.md | [曲面和开放截面](../skills/cad-design/references/surface-modeling.md) | [Fusion](../skills/cad-design/plugins/fusion/references/surface-modeling.md) |
| tolerances.md | [公差与配合](../skills/cad-design/references/tolerances.md) | [Fusion](../skills/cad-design/plugins/fusion/references/tolerances.md) |
| transmission.md | [传动选型与轴系复核](../skills/cad-design/references/transmission.md) | [Fusion](../skills/cad-design/plugins/fusion/references/transmission.md) |

## 设计示例

| 示例 | SOLIDWORKS 静态预检 |
|---|---|
| [assembly.json](../skills/cad-design/examples/assembly.json) | 需要扩展功能 component.create、joint.create、motion.get、occurrence.ground |
| [bracket.json](../skills/cad-design/examples/bracket.json) | 通过 |
| [bushing.json](../skills/cad-design/examples/bushing.json) | 通过 |
| [cube.json](../skills/cad-design/examples/cube.json) | 通过 |
| [enclosure.json](../skills/cad-design/examples/enclosure.json) | 需要扩展功能 modify.shell |
| [flange.json](../skills/cad-design/examples/flange.json) | 通过 |
| [mounting-plate.json](../skills/cad-design/examples/mounting-plate.json) | 通过 |
| [shaft.json](../skills/cad-design/examples/shaft.json) | 通过 |

## Inventor 实机验收

8 个原始示例已通过本地建模检查。详见[原始示例结果](inventor-evidence/original-examples.json)与[Inventor 迁移清单](inventor-migration.md)。
