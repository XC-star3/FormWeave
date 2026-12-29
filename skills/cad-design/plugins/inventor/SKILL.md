# Autodesk Inventor 工程设计

先用 cad_status 检查 inventor。cad_capabilities 返回支持的通用步骤和扩展操作。通过 Inventor.Application 连接，选择已打开的实例。尺寸在 IR 里用 mm 和 deg，原生 COM 内部用 cm 和 rad。按 API 的实际单位换算一次。

## 原生建模

- 用 cad_example 获取四孔板、阶梯轴、法兰、矩形阵列或布尔示例。对 design 执行 cad_validate，确认没有 missing，再执行 cad_build。新建文档使用本机默认 IPT 或 IAM 模板。保存由用户决定。
- 参数关系写入 UserParameters、草图尺寸和特征表达式。只改独立参数。控制孔边距时，直接约束孔心到边界的距离。单独检查更新结果、草图约束、实体体积与圆柱面，不凭特征名称判断钻孔成功。
- cad_inspect 读回真实模型，cad_update 修改本次会话的指定文档。草图状态 51713 表示完全约束，51714 表示欠约束。特征 11778 表示已更新。对孔壁同时检查孔径、轴线和有效长度。
- 通过 cad_apply 给已有零件追加可以独立解析的设计步骤。使用唯一的步骤和参数名称。失败时先查看错误和模型状态。避免自动重放写入。

## 装配与交接

通过 cad_knowledge 读取 examples/assembly.json。每个 component 对应独立 IPT，父文档为 IAM。先固定基座，按轴向和圆心明确唯一的圆边。用 motion_sweep.run 检查各位置，核实恢复结果和干涉。离散采样不能替代连续运动分析。按实际采购边界核对料号、实例数量和关节。

使用 save_part 或 save_assembly 并指定新路径。IAM 与引用的 IPT 一起交接。cad_reopen 需要设计定义，cad_import 可直接读取本地 IPT、IAM 和支持的交换文件。导入实体可能没有原始参数历史。新文件保存之前先确认路径。IPJ、OldVersions 和本地文件操作仅描述当前 Inventor 工作区。

## 专属工具

cad_extension 的参数为 target、document_id、operation 和 params。示例包括 parameters.list、dependency_graph.inspect、mass_properties、geometry.faces、history.undo、view.iso、capture.get、export.step 和 export.3mf。枚举索引从 1 开始。拓扑改变后重新选取并核对数量。仅由本会话记录的改参事务可以撤销和重做。
