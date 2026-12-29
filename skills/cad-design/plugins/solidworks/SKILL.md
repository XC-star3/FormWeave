# SOLIDWORKS 零件

使用 SldWorks.Application 连接，先确定零件模板和活动配置。通过 IEquationMgr 建立全局变量与尺寸方程。系统长度为 m，角度为 rad。先求值方程并重建，再检查特征错误、实体体积和圆柱面。活动配置改变后停止原请求。使用 cad_capabilities 查询当前插件专属操作。
