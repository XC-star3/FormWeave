# 工程装配交付与验收

文中的插件操作描述原生功能，执行前通过 cad_capabilities 确认支持范围。

## 计划和边界

先用 `cad_engineering` 的 `design_plan` 把零件、采购总成、复用数量和关节端点整理成计划。每个 id 表示一个装配位置或一组同位同类件，parent 指向上级 assembly。数量沿父级相乘。相同零件在不同模块中用不同 id 和同一 part_number。骨架不计入物料。先按 build_order 建立骨架和零件，再组合子装配。下面是两套相同支架的最小示例。

```json
{"parts":[{"id":"Pair","kind":"assembly","quantity":2},{"id":"Plate","kind":"make","parent":"Pair","part_number":"P01"},{"id":"Motor","kind":"buy","parent":"Pair","part_number":"Motor-A"},{"id":"Screw","kind":"fastener","parent":"Pair","part_number":"M4x12","quantity":4}],"parameters":{"shaft_pitch":80,"half_pitch":"shaft_pitch / 2"},"production":true}
```

结果应为两块支板、两台电机和八颗螺钉。买件未指定 file_id 时先核对来源。插件操作「component_audit.inspect」 接受同一份计划与目标 document_id，按计划的采购边界核对料号、数量、同号多定义、非叶层实体、根层关节名称和健康状态。第三方总成按约定的采购单元计数。对明确免检的外购件，干涉输入只传需要检查的自制件路径。用 插件操作「assembly_place.clearance」 核对外部接口，零距离需结合安装意图判断。检查同名关节的端点、轴向和范围，名字匹配无法证明运动正确。

## 生成与局部排错

大装配先核对层级和版本，再对关键接口逐项复查。

## 七项工程验收

| 类别 | 检查项 | 验收依据 |
|---|---|---|
| 功能 | input、transmission、output | 指明执行器、动力传递路径和输出动作，分别检查同步与动力来源 |
| 结构 | load_path、location、retention、locking | 检查载荷如何到达支座。逐个接口说明基准、紧固、防拔、防转与防松方法。随父级固定不提供实物紧固 |
| DFM | process、machining_access、wall_and_depth、fits | 核对材料与加工方法、装夹和刀具入口、剩余壁厚、有效牙深、极限配合及首件检验方法 |
| DFA | sequence、tool_access、service_access | 验证装入次序、工具包络、紧固操作和逆向拆卸。相邻面贴合不足以证明能锁紧 |
| 运动 | physical_coupling、travel、clearance | 核对实体传动能否产生联动、限位与净距是否符合要求。区分离散采样、连续轨迹与实物试验 |
| 性能 | self_weight、payload、drive_capacity、stiffness、strength | 使用实际材料、质量、重心和负载力臂。明确额定工况、占空比、制动、强度及挠度依据。区分峰值、额定转动和额定堵转扭矩 |
| CAD | ownership、timeline、constraints、rebuild | 核对组件与物料归属、时间线、草图和设计自由度、改参响应与恢复。分开记录零件和跨文件总装测试 |

输入示例见下方。数值与上下限须同单位。实测、设计值、估算和仿真分别标注来源。没有指定公差时记录偏差，不自行设合格区间。

```json
{"parts":[{"id":"Drive","kind":"buy"},{"id":"Link","kind":"make"}],"production":true,"acceptance":[{"check":"drive_capacity","status":"fail","source":"示例静力矩计算与驱动手册","detail":"水平闭爪空载，单位为 N·m","measured":41.37,"maximum":20,"unit":"N·m"},{"check":"strength","status":"unverified","source":"当前设计评审","detail":"缺少材料许用值与荷载组合"}]}
```

每条记录包含 check、status、source 和 detail。状态为 pass、fail、unverified 或 not_applicable。排除项需写明适用范围和理由。数值字段 measured、unit 与 minimum 或 maximum 一同传入。超界自动判失败，落在界内不会自动提升证据不足的项目。检查 `failed` 及 `incomplete`，同组可同时存在失败和待验证项。结果基于所提交的证据，不能代替加工或实物验证。若线上物料或健康检查失败，CAD 类一并失败。

## 交付记录

记录工程目录与版本、BOM 计划及差异、源件更新状态、关节极位与测量结果、参数扰动及恢复、视图和导出再导入结果。审查源件版本时向 插件操作「design_audit.inspect」 传 `versions=true`，未查询时不得声称全部为最新。分清单零件改参、同文件关联、跨文件更新和真正的工程验算。对未建立的关联和未试验的载荷明确标注。
