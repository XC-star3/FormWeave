# SOLIDWORKS 快速使用

在仓库根目录执行 `.\scripts\setup-solidworks.ps1`，它会安装本地环境并生成 `artifacts/formweave.mcp.json`。将其中的 formweave 服务条目放入 MCP 客户端的配置。安装脚本保留其他客户端设置。

在使用 uv 的客户端中也可以直接配置命令 `uv`，参数依次为 `--directory`、仓库绝对路径、`run`、`--locked`、`--extra`、`solidworks`、`formweave`。此方式不需要激活虚拟环境。

## 通过 AI 修改已有示例

打开 `mounting-plate.SLDPRT` 时使用同名设计定义。示例指令如下。

> 从 cad_example 获取 mounting-plate。对刚刚选定的 SLDPRT 使用 cad_reopen 并传入它的绝对路径和原设计定义。查看特征与方程。将 plate_length 改为 160，报告四个孔心、板厚、体积及重建状态。恢复板长 120，保留内存里的改动，暂不保存。

如果当前打开的是其他文档，先切回该零件。关闭并重新打开的文件需要重新获取 document_id，旧标识不会被自动复用。安装包里的工程数据以 mm、deg 和无量纲数量表达。首版仅支持单配置零件和已列明的插件功能。
