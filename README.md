# Motrix TUI

独立开发的 MotrixLab 终端训练工作台。通过表单选择任务、覆写参数、启动训练和查看日志，不修改官方任务源码。与 Motphys / MotrixLab 无官方隶属关系。

## 安装与启动

需要 Python 3.11+。开发安装：

```bash
uv sync
uv run motrix-tui /path/to/MotrixLab
```

在连接栏填写 MotrixLab 源码仓库路径。项目必须包含 `configs/task`。若存在 `.venv/bin/mxlab` 会自动选中，否则请填写训练环境中的 mxlab **可执行文件路径**，不是一整条 shell 命令。

1. 在“配置训练”选择任务，调整并行环境数和随机种子；留空使用官方默认值。
2. 其他参数使用高级覆写，例如 `algo.agent.learning_rate=0.001`。带空格的值需按 shell 参数规则加引号。
3. 预览命令后启动训练，在“运行日志”查看输出。支持正常停止和强制结束。
4. 在“历史实验”刷新列表，选择一行并按 Enter 查看配置，然后回放。

界面需较宽终端，推荐 120×35 及以上。鼠标点击和 Tab 键均可操作。

## 当前版本边界

这是 0.1 开发版。读取仓库内 YAML 任务列表和 metadata-backed 实验；任务预览为原始配方，不是 Hydra 组合后的配置。可通过“检查完整配置”调用官方 Hydra 预检，高级字段由 mxlab 校验。尚不提供 GPU 诊断、结构化指标曲线、完整配置表单、导出或后台任务恢复。

一次运行一个任务。正常退出在任务运行期间会被阻止；终端被关闭或进程被外部终止时不保证训练存活或自动清理，不要把当前版本用于无人值守任务。运行日志为原始文本，官方终端面板的 ANSI 控制序列不保证完整重现。三维回放使用官方查看器。

数据保存在目标项目的 `.motrix-tui/`（日志和单份预设），建议将此目录加入该项目本地 `.git/info/exclude`。不会改写官方配置文件。历史实验来自 `runs/**/metadata.json`。

## 开发

```bash
uv run pytest
uv run ruff check src tests
```

详见 [设计](docs/design.md)、[实现](docs/implementation.md)、[路线图](docs/roadmap.md)。

## 二次开发入口

默认“开发向导”页先引导加载本地 clone 项目，再为**已注册环境**创建新的 Task 配方。创建后可以检查官方组合配置、预览环境、训练并查看日志。创建操作写入目标项目 `configs/task/<name>/<algorithm>.yaml`，不覆盖已有文件。自定义机器人模型、关节/传感器映射和环境代码生成尚未实现，详见 [二次开发设计](docs/development-workflow.md)。
