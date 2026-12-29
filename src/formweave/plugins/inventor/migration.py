"""Explicit routes for each action of FormFusion e74b4f0. Not a verbatim protocol shim."""

from ...engineering import ACTIONS
from ...engineering.catalog import OPS
from . import Inventor

CORE = {
    "status.get": "cad_status",
    "capabilities.list": "cad_capabilities",
    "knowledge.list": "cad_knowledge",
    "knowledge.read": "cad_knowledge",
    "batch.check": "cad_validate",
    "batch.run": "cad_build / cad_apply",
    "parameters.update": "cad_update",
    "document.activate": "cad_activate",
    "document.new": "cad_new",
    "document.open": "cad_import / cad_reopen",
    "files.open": "cad_import",
    "import.new": "cad_import",
    "robustness_test.run": "cad_robustness",
    "round_stock.create": "cad_recipe(round_stock) + cad_build",
    "skeleton.create": "cad_recipe(skeleton) + cad_build",
    **{
        key + "." + action: "cad_engineering(" + key + ")"
        for key, (action, _) in ACTIONS.items()
    },
    **{
        "task." + action: "cad_task(" + action + ")"
        for action in ("get", "list", "cancel", "takeover")
    },
}
LIMITED = {
    "hubs.list": "Fusion 云端 Hub 无本地等价物。可查询 projects.list 获取本机 IPJ 项目。",
    "hubs.get": "无法读取 Fusion Hub 身份。projects.get 返回当前 Inventor 项目。",
    "export.f3d": "Inventor 不能原生写出 F3D。保存 IPT、IAM 或导出 STEP。",
    "native.read": "Fusion 原生 MCP 请求不能直接转发。使用 cad_inspect 和插件只读操作。",
    "native.create": "Fusion 原生对象不能直接创建。使用 cad_build 或 cad_apply。",
    "native.update": "Fusion 原生对象不能直接更新。使用 cad_update 和插件扩展。",
    "native.schema": "Fusion 原生工具定义不适用于 Inventor。使用 cad_capabilities 和 api_search.search。",
}
NOTES = {
    "transform.scale": "用 derive.create 按比例派生已保存的 IPT，保留源文件。不能原地缩放任意实体。",
    "inspect.licensing": "仅报告可连接性和版本，不能读取 Autodesk 订阅明细。",
    "history.undo": "只撤销当前文档由 FormWeave 记录的最后一次改参事务。",
    "history.redo": "只重做本次会话已记录的改参事务。",
    "task.takeover": "使用控制令牌在当前服务会话内转交控制权，重启后不保留。",
    "thread.create": "生成原生螺纹标注，不切出实体牙形。",
    "motion_sweep.run": "按指定角度采样并检查干涉。不能替代连续碰撞或动力学验证。",
    "assembly_place.insert": "使用本地 IAM 或 IPT 与平移向量。未提供任意欧拉角初始姿态。",
    "occurrence.ground_to_parent": "支持顶层实例固定。嵌套父级固定语义需单独处理。",
    "motion_link.list": "仅列出本会话登记的角度关系。",
    "motion_link.create": "按角度方程建立两个旋转关节的传动关系。",
    "rigid_group.create": "以三组齐平约束保持轴向对齐零件的相对位置。",
    "rigid_group.list": "读取由本插件命名的齐平约束组。",
    "joint.create": "以指定轴向的唯一圆边定义关节。未实现销槽关节。",
    "joint.update": "支持切换原生关节类型，保留原生定位参考。",
    "visual_review.capture": "多视图 PNG，暂不带剖切、隐藏或渐隐选项。",
    "derive.create": "按本地 IPT 路径和统一比例派生实体。",
    "component_audit.inspect": "按料号、采购边界、数量、根级关节和健康状态核对。",
    "geometry.select": "以几何类别、方向、半径、法向及数量选择。拓扑变化后重新选择。",
    "document.save": "仅对指定并核实路径的已保存文档调用原生保存。",
    "modify.delete": "使用特征索引和准确名称确认，仅支持零件特征。",
    "sketch_solver.constrain": "实体索引为当前草图中从 1 开始的编号。",
    "assembly_constraint.plan": "离线规划，原生装配另可用 assembly_constraint.create 创建配合或齐平。",
    "export.3mf": "使用 Inventor 实体三角网格生成毫米制 3MF，仅处理零件。",
    "appearance.material": "按本机材料库和材质名称设置当前零件。",
    "appearance.appearance": "按本机外观库和名称设置当前零件。",
    "external_component.update": "重算源文档和装配。不下载 Fusion 云端新版本。",
    "snapshot.take": "内存快照，单会话每文档保留最近 32 份。",
    "snapshot.get": "仅返回该文档本会话的快照。",
    "timeline_audit.group": "对连续特征创建 Inventor 浏览器文件夹。",
    "view.focus": "选择实体并适配当前视图。",
}
LOCAL = {"projects", "folders", "files", "versions", "project_asset", "save"}
# Observations from the desktop and offline regression runs, not inferred from availability.
DESKTOP = set(
    """status.get capabilities.list batch.check batch.run parameters.set parameters.update
plate.create plate.verify sketch.create sketch.describe sketch_geometry.point sketch_geometry.line
sketch_geometry.rectangle sketch_geometry.circle sketch_geometry.slot sketch_geometry.polygon
dimensions.distance dimensions.diameter constraints.horizontal construction.plane
feature.extrude feature.revolve feature.loft feature.pipe hole.through hole.blind hole.counterbore hole.countersink
modify.fillet modify.chamfer modify.shell modify.draft modify.thicken pattern.circular pattern.rectangular
boolean.join boolean.cut boolean.intersect transform.move transform.rotate transform.copy split.body
component.create occurrence.ground joint.create motion.get motion.limits motion.set interference.check
bom.list motion_sweep.run assembly_place.insert assembly_place.get assembly_place.clearance rigid_group.create rigid_group.list
inspect.summary inspect.selection inspect.bodies validate.check analyze.summary parameters.get parameters.list parameters.create
geometry.select geometry.faces geometry.edges geometry.vertices measure.distance measure.area
appearance.color appearance.libraries snapshot.take compare.delta history.undo history.redo
timeline_audit.group view.iso view.highlight capture.get export.step export.stl export.dxf export.3mf
sketch.list sketch.describe sketch_solver.get parameter_group.favorites dependency_graph.inspect dfm.inspect
api_search.search projects.get projects.list document.new document.open files.open import.new edit_in_place.get
robustness_test.run round_stock.create skeleton.create task.get derive.create transform.scale""".split()
)

DESKTOP.update(
    """appearance.appearance appearance.material assembly_overview.get compare.diff component.instance component.list component.rename component_audit.inspect constraints.coincident constraints.collinear constraints.concentric constraints.equal constraints.fixed constraints.midpoint constraints.parallel constraints.perpendicular constraints.smooth constraints.symmetric constraints.tangent constraints.vertical construction.axis construction.point design_audit.inspect design_intent.get dimensions.angle dimensions.radius document.activate document.list document.save external_component.insert external_component.list external_component.replace external_component.update fastener.insert feature.sweep files.get files.list files.search folders.get folders.list history.list inspect.licensing inspect.timeline joint.list joint.update measure.angle measure.length measure.volume modify.delete motion_link.create motion_link.list occurrence.get occurrence.ground_to_parent occurrence.position parameter_group.create pattern.mirror project_asset.close_clean project_asset.copy project_asset.new_folder projection.create projects.search properties.get repair.parameter save.save save.save_as save_part sketch_geometry.arc sketch_geometry.spline sketch_solver.constrain snapshot.get snapshot.take split.face thread.create timeline_audit.get versions.get versions.list view.back view.bottom view.fit view.focus view.front view.left view.right view.top visual_review.capture""".split()
)


def routes(query=""):
    result = []
    for tool, actions in OPS.items():
        for action in actions:
            op = tool + "." + action
            if query.casefold() not in op.casefold():
                continue
            note = NOTES.get(op, "")
            if op in LIMITED:
                route = "—"
                scope = "Fusion 专属"
                note = LIMITED[op]
            elif op in CORE:
                route = CORE[op]
                scope = "通用工具"
            elif op == "transform.scale":
                route = "cad_extension(derive.create)"
                scope = "替代流程"
            elif op in Inventor.operations:
                route = "CAD IR / " + op
                scope = "原生步骤"
            elif op in Inventor.extensions:
                route = "cad_extension(" + op + ")"
                scope = "插件操作"
            else:
                raise RuntimeError("Unmapped upstream action " + op)
            if tool in LOCAL:
                scope = "本地对应"
                note = note or "使用本地文件、IPJ 或 OldVersions，不访问云端。"
            if op in DESKTOP:
                evidence = "实机用例"
            elif op in LIMITED:
                evidence = "不适用"
            elif op in {
                "mechanics.check",
                "dfm.check",
                "design_intent.plan",
                "design_plan.check",
                "design_audit.check",
                "dependency_graph.check",
                "skeleton.plan",
                "motion_sweep.check",
                "robustness_test.check",
                "knowledge.list",
                "knowledge.read",
                "task.takeover",
                "task.cancel",
                "task.list",
                "assembly_constraint.plan",
            }:
                evidence = "离线测试"
            else:
                evidence = "待逐项验证"
            result.append(
                dict(
                    operation=op, route=route, scope=scope, evidence=evidence, note=note
                )
            )
    return result
