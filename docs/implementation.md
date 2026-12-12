# 实现说明

## 模块

- `src/motrix_tui/__main__.py`：解析可选项目路径并启动应用。
- `project.py`：扫描 configs/task 下的 YAML，读取 runs 中 metadata.json，构建训练 argv。
- `runner.py`：异步读取合并后的 stdout/stderr，同步追加完整日志，管理单个子进程组。
- `app.py`：连接项目、任务配方预览、常用字段、预设、训练与日志、历史实验回放。

预设存储于 `.motrix-tui/preset.json`，仅保存任务、参数与高级覆写，不保存执行文件。日志按微秒时间戳生成 `.motrix-tui/logs/*.log`。暂不引入数据库和网络服务。

## 扩展方式

增加操作应优先复用官方 mxlab 子命令，并在 adapter 层构造 argv，不能在 UI 中拼接 shell 命令。增加结构化指标时单独编写数据源适配器，不把日志文本解析当作稳定的框架契约。

## 验证

测试覆盖任务与实验发现、含空格参数边界、非法数值、真实子进程输出/退出码、POSIX 停止，以及 Textual 中预览与预设交互。真实训练需要用户配置好的 MotrixLab 环境和 GPU；这里不自动同步或重装训练环境。

验收命令：`uv run pytest`、`uv run ruff check src tests`。实际执行结果见工作交付记录；这些测试不代表官方训练或三维查看器已通过验证。

## 本次验收记录

- 本地 Python 3.14.7、Textual 8.2.8 环境执行测试与 lint。
- 真实 MotrixLab 工作目录读取到 132 个任务配方、2 条 metadata-backed 实验记录；未启动该项目训练。
- 无头界面测试覆盖预览、预设与完整替身训练进程的日志/退出流程，阻止运行时正常退出。
- 真实 GPU、Windows、三维回放、Hydra 最终配置解析尚未验收。
