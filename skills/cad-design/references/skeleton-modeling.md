# 骨架与参数传递

文中的插件操作描述原生功能，执行前通过 cad_capabilities 确认支持范围。

先写设计不变量。比如电机座与输出轴保持同轴，孔距由供应商决定，臂长可调，外壳要避让整个运动包络。按整机、模块、接口、局部几何分层，让下游读取上游，避免相邻零件互相投影。

1. 建用户参数，注明单位、名义值、可调整范围和来源。将常改项在 目标 CAD 中设为收藏。区分径向间隙与直径间隙。若每侧留 `radial_gap`，孔径取 `shaft_dia + 2 * radial_gap`。
2. 以原点和基准面组织轴线、孔心、行程端点和避让边界。分开运动链、接口孔组和外形草图。中心线用构造线，非闭合骨架无需拉伸轮廓。
3. 在 `cad_engineering` 的 `skeleton` 中先生成独立轴距草图。审查返回的参数顺序和 job，经授权新建时用相同 params 调用 `create`。每个 span 从所选平面的局部原点沿局部 x 或 y 建一条全约束构造线。多个 span 不会自动首尾串联。
4. 若需连续多轴布局，使用草图端点引用、重合、水平或角度约束和驱动尺寸。Hybrid 可把 plan 的步骤放在明确归属的批任务前，复用已有文档时先检查重名参数及单位。装配用单独的骨架 Part，核定版本后派生接口。
5. 同文档用 插件操作「projection.create」，传目标草图、目标组件及源曲线或点的 当前插件 token，默认保持关联。跨文档用 插件操作「derive.create」，指定已保存且无未保存修改的源文档及根层草图、实体或构造面。仅选必需对象，收藏参数按需引入。改参后查源和目标尺寸，确认关联有效。

```json
{"parameters":{"joint_pitch":120,"brace":"joint_pitch / 2"},"spans":[{"name":"Pitch","parameter":"joint_pitch"},{"name":"Brace","parameter":"brace","plane":"XZ","axis":"y"}]}
```

用 `cad_engineering` 的 `design_audit` 的 `parameters.dependencies` 检查已声明名称的依赖。表达式和单位由 目标 CAD 最终求值。它不能判定跨文件循环，派生或在位编辑前须画清文件引用方向。
