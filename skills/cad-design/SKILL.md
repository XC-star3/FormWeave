---
name: cad-design
description: 用 FormWeave 规划机械零件、计算传动与结构、审查 CNC/FDM 工艺，在 Fusion、Inventor 或 SOLIDWORKS 建立和核验可编辑的原生模型。
---

# FormWeave 参数化设计

先明确功能、材料、工艺、承载路径、关键接口、可变参数和验收量。用用户的语言报告输入、实测、风险与未验证项。

1. 用 cad_knowledge 查找资料和示例。用 cad_engineering 做离线计算、装配规划或工艺预检。设计依据见 [结构设计](references/structural-design.md)、[传动](references/transmission.md)、[轻量化](references/lightweighting.md)、[加工](references/manufacturing.md) 和 [打印](references/3d-printing.md)。
2. 明确目标软件，调用 cad_status 和 cad_capabilities。没有可用软件时可以交付设计定义和计算。仅对目标插件查询专属知识和操作，本文档中的上游示例需通过当前能力预检。
3. 按 [参数](references/parametric-design.md)、[草图](references/sketch-constraints.md) 与 [实体](references/solid-modeling.md) 组织步骤。长度默认 mm，角度 deg。先 cad_validate 再 cad_build。完整设计在新文档执行。单独创建的原生模型互不联动。
4. 修改前用 cad_inspect 核对文档与配置。cad_update 只改明确指定的参数。重建后比较实际几何、特征健康度和约束。写入超时、文档变化或选择数量异常时停止，先查模型，不重复提交。
5. 按 [工程验收](references/engineering-workflow.md) 报告通过、失败、不适用和未验证。几何正确不能证明承载能力。保存、导出与覆盖现有文件需要明确的目标。
