# FormFusion 到 Inventor 的操作对照

基准为 [FormFusion e74b4f0](https://github.com/XC-star3/FormFusion/tree/e74b4f0)。208 项操作中，186 项有相应桌面实机用例，15 项由离线单元测试覆盖，7 项为 Fusion 专属。表内原生步骤通过 cad_build 或 cad_apply 提交，插件操作通过 cad_extension 调用。实机用例包括等效流程和接口冒烟测试，不代表所有参数与返回值与原项目完全一致。参见[复测方法及限制](inventor.md)。

| FormFusion 操作 | FormWeave 入口 | 适用范围 | 证据 | 限制或说明 |
| --- | --- | --- | --- | --- |
| `design_intent.plan` | `cad_engineering(design_intent)` | 通用工具 | 离线测试 |  |
| `design_intent.get` | `cad_extension(design_intent.get)` | 插件操作 | 实机用例 |  |
| `design_audit.check` | `cad_engineering(design_audit)` | 通用工具 | 离线测试 |  |
| `design_audit.inspect` | `cad_extension(design_audit.inspect)` | 插件操作 | 实机用例 |  |
| `robustness_test.check` | `cad_engineering(robustness_test)` | 通用工具 | 离线测试 |  |
| `robustness_test.run` | `cad_robustness` | 通用工具 | 实机用例 |  |
| `skeleton.plan` | `cad_engineering(skeleton)` | 通用工具 | 离线测试 |  |
| `skeleton.create` | `cad_recipe(skeleton) + cad_build` | 通用工具 | 实机用例 |  |
| `projection.create` | `cad_extension(projection.create)` | 插件操作 | 实机用例 |  |
| `derive.create` | `cad_extension(derive.create)` | 插件操作 | 实机用例 | 按本地 IPT 路径和统一比例派生实体。 |
| `external_component.list` | `cad_extension(external_component.list)` | 插件操作 | 实机用例 |  |
| `external_component.insert` | `cad_extension(external_component.insert)` | 插件操作 | 实机用例 |  |
| `external_component.replace` | `cad_extension(external_component.replace)` | 插件操作 | 实机用例 |  |
| `external_component.update` | `cad_extension(external_component.update)` | 插件操作 | 实机用例 | 重算源文档和装配。不下载 Fusion 云端新版本。 |
| `rigid_group.list` | `cad_extension(rigid_group.list)` | 插件操作 | 实机用例 | 读取由本插件命名的齐平约束组。 |
| `rigid_group.create` | `cad_extension(rigid_group.create)` | 插件操作 | 实机用例 | 以三组齐平约束保持轴向对齐零件的相对位置。 |
| `motion_link.list` | `cad_extension(motion_link.list)` | 插件操作 | 实机用例 | 仅列出本会话登记的角度关系。 |
| `motion_link.create` | `cad_extension(motion_link.create)` | 插件操作 | 实机用例 | 按角度方程建立两个旋转关节的传动关系。 |
| `assembly_constraint.plan` | `cad_engineering(assembly_constraint)` | 通用工具 | 离线测试 | 离线规划，原生装配另可用 assembly_constraint.create 创建配合或齐平。 |
| `edit_in_place.get` | `cad_extension(edit_in_place.get)` | 插件操作 | 实机用例 |  |
| `bom.list` | `cad_extension(bom.list)` | 插件操作 | 实机用例 |  |
| `fastener.insert` | `cad_extension(fastener.insert)` | 插件操作 | 实机用例 |  |
| `project_asset.new_folder` | `cad_extension(project_asset.new_folder)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `project_asset.copy` | `cad_extension(project_asset.copy)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `project_asset.close_clean` | `cad_extension(project_asset.close_clean)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `assembly_overview.get` | `cad_extension(assembly_overview.get)` | 插件操作 | 实机用例 |  |
| `assembly_place.insert` | `cad_extension(assembly_place.insert)` | 插件操作 | 实机用例 | 使用本地 IAM 或 IPT 与平移向量。未提供任意欧拉角初始姿态。 |
| `assembly_place.get` | `cad_extension(assembly_place.get)` | 插件操作 | 实机用例 |  |
| `assembly_place.clearance` | `cad_extension(assembly_place.clearance)` | 插件操作 | 实机用例 |  |
| `timeline_audit.get` | `cad_extension(timeline_audit.get)` | 插件操作 | 实机用例 |  |
| `timeline_audit.group` | `cad_extension(timeline_audit.group)` | 插件操作 | 实机用例 | 对连续特征创建 Inventor 浏览器文件夹。 |
| `sketch_solver.get` | `cad_extension(sketch_solver.get)` | 插件操作 | 实机用例 |  |
| `sketch_solver.constrain` | `cad_extension(sketch_solver.constrain)` | 插件操作 | 实机用例 | 实体索引为当前草图中从 1 开始的编号。 |
| `parameter_group.create` | `cad_extension(parameter_group.create)` | 插件操作 | 实机用例 |  |
| `parameter_group.favorites` | `cad_extension(parameter_group.favorites)` | 插件操作 | 实机用例 |  |
| `repair.parameter` | `cad_extension(repair.parameter)` | 插件操作 | 实机用例 |  |
| `visual_review.capture` | `cad_extension(visual_review.capture)` | 插件操作 | 实机用例 | 多视图 PNG，暂不带剖切、隐藏或渐隐选项。 |
| `round_stock.create` | `cad_recipe(round_stock) + cad_build` | 通用工具 | 实机用例 |  |
| `design_plan.check` | `cad_engineering(design_plan)` | 通用工具 | 离线测试 |  |
| `component_audit.inspect` | `cad_extension(component_audit.inspect)` | 插件操作 | 实机用例 | 按料号、采购边界、数量、根级关节和健康状态核对。 |
| `dependency_graph.check` | `cad_engineering(dependency_graph)` | 通用工具 | 离线测试 |  |
| `dependency_graph.inspect` | `cad_extension(dependency_graph.inspect)` | 插件操作 | 实机用例 |  |
| `motion_sweep.check` | `cad_engineering(motion_sweep)` | 通用工具 | 离线测试 |  |
| `motion_sweep.run` | `cad_extension(motion_sweep.run)` | 插件操作 | 实机用例 | 按指定角度采样并检查干涉。不能替代连续碰撞或动力学验证。 |
| `status.get` | `cad_status` | 通用工具 | 实机用例 |  |
| `capabilities.list` | `cad_capabilities` | 通用工具 | 实机用例 |  |
| `knowledge.list` | `cad_knowledge` | 通用工具 | 离线测试 |  |
| `knowledge.read` | `cad_knowledge` | 通用工具 | 离线测试 |  |
| `document.list` | `cad_extension(document.list)` | 插件操作 | 实机用例 |  |
| `document.new` | `cad_new` | 通用工具 | 实机用例 |  |
| `document.activate` | `cad_activate` | 通用工具 | 实机用例 |  |
| `document.open` | `cad_import / cad_reopen` | 通用工具 | 实机用例 |  |
| `document.save` | `cad_extension(document.save)` | 插件操作 | 实机用例 | 仅对指定并核实路径的已保存文档调用原生保存。 |
| `hubs.list` | `—` | Fusion 专属 | 不适用 | Fusion 云端 Hub 无本地等价物。可查询 projects.list 获取本机 IPJ 项目。 |
| `hubs.get` | `—` | Fusion 专属 | 不适用 | 无法读取 Fusion Hub 身份。projects.get 返回当前 Inventor 项目。 |
| `projects.list` | `cad_extension(projects.list)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `projects.search` | `cad_extension(projects.search)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `projects.get` | `cad_extension(projects.get)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `folders.list` | `cad_extension(folders.list)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `folders.get` | `cad_extension(folders.get)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `files.list` | `cad_extension(files.list)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `files.search` | `cad_extension(files.search)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `files.get` | `cad_extension(files.get)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `files.open` | `cad_import` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `versions.list` | `cad_extension(versions.list)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `versions.get` | `cad_extension(versions.get)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `import.new` | `cad_import` | 通用工具 | 实机用例 |  |
| `save.save` | `cad_extension(save.save)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `save.save_as` | `cad_extension(save.save_as)` | 本地对应 | 实机用例 | 使用本地文件、IPJ 或 OldVersions，不访问云端。 |
| `inspect.summary` | `cad_extension(inspect.summary)` | 插件操作 | 实机用例 |  |
| `inspect.bodies` | `cad_extension(inspect.bodies)` | 插件操作 | 实机用例 |  |
| `inspect.selection` | `cad_extension(inspect.selection)` | 插件操作 | 实机用例 |  |
| `inspect.timeline` | `cad_extension(inspect.timeline)` | 插件操作 | 实机用例 |  |
| `inspect.licensing` | `cad_extension(inspect.licensing)` | 插件操作 | 实机用例 | 仅报告可连接性和版本，不能读取 Autodesk 订阅明细。 |
| `history.list` | `cad_extension(history.list)` | 插件操作 | 实机用例 |  |
| `history.undo` | `cad_extension(history.undo)` | 插件操作 | 实机用例 | 只撤销当前文档由 FormWeave 记录的最后一次改参事务。 |
| `history.redo` | `cad_extension(history.redo)` | 插件操作 | 实机用例 | 只重做本次会话已记录的改参事务。 |
| `api_search.search` | `cad_extension(api_search.search)` | 插件操作 | 实机用例 |  |
| `parameters.list` | `cad_extension(parameters.list)` | 插件操作 | 实机用例 |  |
| `parameters.get` | `cad_extension(parameters.get)` | 插件操作 | 实机用例 |  |
| `parameters.set` | `CAD IR / parameters.set` | 原生步骤 | 实机用例 |  |
| `parameters.create` | `cad_extension(parameters.create)` | 插件操作 | 实机用例 |  |
| `parameters.update` | `cad_update` | 通用工具 | 实机用例 |  |
| `sketch.list` | `cad_extension(sketch.list)` | 插件操作 | 实机用例 |  |
| `sketch.create` | `CAD IR / sketch.create` | 原生步骤 | 实机用例 |  |
| `sketch.describe` | `CAD IR / sketch.describe` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.point` | `CAD IR / sketch_geometry.point` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.line` | `CAD IR / sketch_geometry.line` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.rectangle` | `CAD IR / sketch_geometry.rectangle` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.circle` | `CAD IR / sketch_geometry.circle` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.arc` | `CAD IR / sketch_geometry.arc` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.spline` | `CAD IR / sketch_geometry.spline` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.slot` | `CAD IR / sketch_geometry.slot` | 原生步骤 | 实机用例 |  |
| `sketch_geometry.polygon` | `CAD IR / sketch_geometry.polygon` | 原生步骤 | 实机用例 |  |
| `constraints.coincident` | `CAD IR / constraints.coincident` | 原生步骤 | 实机用例 |  |
| `constraints.horizontal` | `CAD IR / constraints.horizontal` | 原生步骤 | 实机用例 |  |
| `constraints.vertical` | `CAD IR / constraints.vertical` | 原生步骤 | 实机用例 |  |
| `constraints.parallel` | `CAD IR / constraints.parallel` | 原生步骤 | 实机用例 |  |
| `constraints.perpendicular` | `CAD IR / constraints.perpendicular` | 原生步骤 | 实机用例 |  |
| `constraints.tangent` | `CAD IR / constraints.tangent` | 原生步骤 | 实机用例 |  |
| `constraints.concentric` | `CAD IR / constraints.concentric` | 原生步骤 | 实机用例 |  |
| `constraints.equal` | `CAD IR / constraints.equal` | 原生步骤 | 实机用例 |  |
| `constraints.midpoint` | `CAD IR / constraints.midpoint` | 原生步骤 | 实机用例 |  |
| `constraints.symmetric` | `CAD IR / constraints.symmetric` | 原生步骤 | 实机用例 |  |
| `constraints.collinear` | `CAD IR / constraints.collinear` | 原生步骤 | 实机用例 |  |
| `constraints.fixed` | `CAD IR / constraints.fixed` | 原生步骤 | 实机用例 |  |
| `constraints.smooth` | `CAD IR / constraints.smooth` | 原生步骤 | 实机用例 |  |
| `dimensions.distance` | `CAD IR / dimensions.distance` | 原生步骤 | 实机用例 |  |
| `dimensions.angle` | `CAD IR / dimensions.angle` | 原生步骤 | 实机用例 |  |
| `dimensions.radius` | `CAD IR / dimensions.radius` | 原生步骤 | 实机用例 |  |
| `dimensions.diameter` | `CAD IR / dimensions.diameter` | 原生步骤 | 实机用例 |  |
| `construction.plane` | `CAD IR / construction.plane` | 原生步骤 | 实机用例 |  |
| `construction.axis` | `CAD IR / construction.axis` | 原生步骤 | 实机用例 |  |
| `construction.point` | `CAD IR / construction.point` | 原生步骤 | 实机用例 |  |
| `feature.extrude` | `CAD IR / feature.extrude` | 原生步骤 | 实机用例 |  |
| `feature.revolve` | `CAD IR / feature.revolve` | 原生步骤 | 实机用例 |  |
| `feature.loft` | `CAD IR / feature.loft` | 原生步骤 | 实机用例 |  |
| `feature.sweep` | `CAD IR / feature.sweep` | 原生步骤 | 实机用例 |  |
| `feature.pipe` | `CAD IR / feature.pipe` | 原生步骤 | 实机用例 |  |
| `modify.fillet` | `CAD IR / modify.fillet` | 原生步骤 | 实机用例 |  |
| `modify.chamfer` | `CAD IR / modify.chamfer` | 原生步骤 | 实机用例 |  |
| `modify.shell` | `CAD IR / modify.shell` | 原生步骤 | 实机用例 |  |
| `modify.draft` | `CAD IR / modify.draft` | 原生步骤 | 实机用例 |  |
| `modify.thicken` | `CAD IR / modify.thicken` | 原生步骤 | 实机用例 |  |
| `modify.delete` | `cad_extension(modify.delete)` | 插件操作 | 实机用例 | 使用特征索引和准确名称确认，仅支持零件特征。 |
| `hole.through` | `CAD IR / hole.through` | 原生步骤 | 实机用例 |  |
| `hole.blind` | `CAD IR / hole.blind` | 原生步骤 | 实机用例 |  |
| `hole.counterbore` | `CAD IR / hole.counterbore` | 原生步骤 | 实机用例 |  |
| `hole.countersink` | `CAD IR / hole.countersink` | 原生步骤 | 实机用例 |  |
| `thread.create` | `CAD IR / thread.create` | 原生步骤 | 实机用例 | 生成原生螺纹标注，不切出实体牙形。 |
| `boolean.join` | `CAD IR / boolean.join` | 原生步骤 | 实机用例 |  |
| `boolean.cut` | `CAD IR / boolean.cut` | 原生步骤 | 实机用例 |  |
| `boolean.intersect` | `CAD IR / boolean.intersect` | 原生步骤 | 实机用例 |  |
| `pattern.mirror` | `CAD IR / pattern.mirror` | 原生步骤 | 实机用例 |  |
| `pattern.circular` | `CAD IR / pattern.circular` | 原生步骤 | 实机用例 |  |
| `pattern.rectangular` | `CAD IR / pattern.rectangular` | 原生步骤 | 实机用例 |  |
| `transform.copy` | `CAD IR / transform.copy` | 原生步骤 | 实机用例 |  |
| `transform.scale` | `cad_extension(derive.create)` | 替代流程 | 实机用例 | 用 derive.create 按比例派生已保存的 IPT，保留源文件。不能原地缩放任意实体。 |
| `transform.move` | `CAD IR / transform.move` | 原生步骤 | 实机用例 |  |
| `transform.rotate` | `CAD IR / transform.rotate` | 原生步骤 | 实机用例 |  |
| `split.body` | `CAD IR / split.body` | 原生步骤 | 实机用例 |  |
| `split.face` | `CAD IR / split.face` | 原生步骤 | 实机用例 |  |
| `component.list` | `CAD IR / component.list` | 原生步骤 | 实机用例 |  |
| `component.create` | `CAD IR / component.create` | 原生步骤 | 实机用例 |  |
| `component.instance` | `CAD IR / component.instance` | 原生步骤 | 实机用例 |  |
| `component.rename` | `CAD IR / component.rename` | 原生步骤 | 实机用例 |  |
| `occurrence.get` | `CAD IR / occurrence.get` | 原生步骤 | 实机用例 |  |
| `occurrence.ground` | `CAD IR / occurrence.ground` | 原生步骤 | 实机用例 |  |
| `occurrence.position` | `CAD IR / occurrence.position` | 原生步骤 | 实机用例 |  |
| `occurrence.ground_to_parent` | `CAD IR / occurrence.ground_to_parent` | 原生步骤 | 实机用例 | 支持顶层实例固定。嵌套父级固定语义需单独处理。 |
| `joint.list` | `CAD IR / joint.list` | 原生步骤 | 实机用例 |  |
| `joint.create` | `CAD IR / joint.create` | 原生步骤 | 实机用例 | 以指定轴向的唯一圆边定义关节。未实现销槽关节。 |
| `joint.update` | `cad_extension(joint.update)` | 插件操作 | 实机用例 | 支持切换原生关节类型，保留原生定位参考。 |
| `motion.get` | `CAD IR / motion.get` | 原生步骤 | 实机用例 |  |
| `motion.limits` | `CAD IR / motion.limits` | 原生步骤 | 实机用例 |  |
| `motion.set` | `CAD IR / motion.set` | 原生步骤 | 实机用例 |  |
| `interference.check` | `CAD IR / interference.check` | 原生步骤 | 实机用例 |  |
| `measure.distance` | `cad_extension(measure.distance)` | 插件操作 | 实机用例 |  |
| `measure.angle` | `cad_extension(measure.angle)` | 插件操作 | 实机用例 |  |
| `measure.length` | `cad_extension(measure.length)` | 插件操作 | 实机用例 |  |
| `measure.area` | `cad_extension(measure.area)` | 插件操作 | 实机用例 |  |
| `measure.volume` | `cad_extension(measure.volume)` | 插件操作 | 实机用例 |  |
| `geometry.select` | `cad_extension(geometry.select)` | 插件操作 | 实机用例 | 以几何类别、方向、半径、法向及数量选择。拓扑变化后重新选择。 |
| `geometry.faces` | `cad_extension(geometry.faces)` | 插件操作 | 实机用例 |  |
| `geometry.edges` | `cad_extension(geometry.edges)` | 插件操作 | 实机用例 |  |
| `geometry.vertices` | `cad_extension(geometry.vertices)` | 插件操作 | 实机用例 |  |
| `properties.get` | `cad_extension(properties.get)` | 插件操作 | 实机用例 |  |
| `mechanics.check` | `cad_engineering(mechanics)` | 通用工具 | 离线测试 |  |
| `dfm.check` | `cad_engineering(dfm)` | 通用工具 | 离线测试 |  |
| `dfm.inspect` | `cad_extension(dfm.inspect)` | 插件操作 | 实机用例 |  |
| `validate.check` | `cad_extension(validate.check)` | 插件操作 | 实机用例 |  |
| `analyze.summary` | `cad_extension(analyze.summary)` | 插件操作 | 实机用例 |  |
| `appearance.libraries` | `cad_extension(appearance.libraries)` | 插件操作 | 实机用例 |  |
| `appearance.material` | `cad_extension(appearance.material)` | 插件操作 | 实机用例 | 按本机材料库和材质名称设置当前零件。 |
| `appearance.appearance` | `cad_extension(appearance.appearance)` | 插件操作 | 实机用例 | 按本机外观库和名称设置当前零件。 |
| `appearance.color` | `cad_extension(appearance.color)` | 插件操作 | 实机用例 |  |
| `view.iso` | `cad_extension(view.iso)` | 插件操作 | 实机用例 |  |
| `view.front` | `cad_extension(view.front)` | 插件操作 | 实机用例 |  |
| `view.top` | `cad_extension(view.top)` | 插件操作 | 实机用例 |  |
| `view.left` | `cad_extension(view.left)` | 插件操作 | 实机用例 |  |
| `view.right` | `cad_extension(view.right)` | 插件操作 | 实机用例 |  |
| `view.back` | `cad_extension(view.back)` | 插件操作 | 实机用例 |  |
| `view.bottom` | `cad_extension(view.bottom)` | 插件操作 | 实机用例 |  |
| `view.fit` | `cad_extension(view.fit)` | 插件操作 | 实机用例 |  |
| `view.focus` | `cad_extension(view.focus)` | 插件操作 | 实机用例 | 选择实体并适配当前视图。 |
| `view.highlight` | `cad_extension(view.highlight)` | 插件操作 | 实机用例 |  |
| `capture.get` | `cad_extension(capture.get)` | 插件操作 | 实机用例 |  |
| `export.step` | `cad_extension(export.step)` | 插件操作 | 实机用例 |  |
| `export.stl` | `cad_extension(export.stl)` | 插件操作 | 实机用例 |  |
| `export.3mf` | `cad_extension(export.3mf)` | 插件操作 | 实机用例 | 使用 Inventor 实体三角网格生成毫米制 3MF，仅处理零件。 |
| `export.f3d` | `—` | Fusion 专属 | 不适用 | Inventor 不能原生写出 F3D。保存 IPT、IAM 或导出 STEP。 |
| `export.dxf` | `cad_extension(export.dxf)` | 插件操作 | 实机用例 |  |
| `batch.run` | `cad_build / cad_apply` | 通用工具 | 实机用例 |  |
| `batch.check` | `cad_validate` | 通用工具 | 实机用例 |  |
| `task.get` | `cad_task(get)` | 通用工具 | 实机用例 |  |
| `task.cancel` | `cad_task(cancel)` | 通用工具 | 离线测试 |  |
| `task.list` | `cad_task(list)` | 通用工具 | 离线测试 |  |
| `task.takeover` | `cad_task(takeover)` | 通用工具 | 离线测试 | 使用控制令牌在当前服务会话内转交控制权，重启后不保留。 |
| `snapshot.take` | `cad_extension(snapshot.take)` | 插件操作 | 实机用例 | 内存快照，单会话每文档保留最近 32 份。 |
| `snapshot.get` | `cad_extension(snapshot.get)` | 插件操作 | 实机用例 | 仅返回该文档本会话的快照。 |
| `compare.diff` | `cad_extension(compare.diff)` | 插件操作 | 实机用例 |  |
| `compare.delta` | `cad_extension(compare.delta)` | 插件操作 | 实机用例 |  |
| `plate.create` | `CAD IR / plate.create` | 原生步骤 | 实机用例 |  |
| `plate.verify` | `cad_extension(plate.verify)` | 插件操作 | 实机用例 |  |
| `native.schema` | `—` | Fusion 专属 | 不适用 | Fusion 原生工具定义不适用于 Inventor。使用 cad_capabilities 和 api_search.search。 |
| `native.read` | `—` | Fusion 专属 | 不适用 | Fusion 原生 MCP 请求不能直接转发。使用 cad_inspect 和插件只读操作。 |
| `native.create` | `—` | Fusion 专属 | 不适用 | Fusion 原生对象不能直接创建。使用 cad_build 或 cad_apply。 |
| `native.update` | `—` | Fusion 专属 | 不适用 | Fusion 原生对象不能直接更新。使用 cad_update 和插件扩展。 |
