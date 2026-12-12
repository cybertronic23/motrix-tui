"""Textual views; execution and filesystem access live in separate adapters."""

import json
import shlex
from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    RichLog,
    Select,
    Static,
    TabbedContent,
    TabPane,
    TextArea,
)

from motrix_tui.project import Project, command, create_task
from motrix_tui.runner import Runner


class Workbench(App):
    TITLE = "Motrix TUI"
    SUB_TITLE = "Independent training workbench"
    BINDINGS = [("ctrl+q", "quit", "退出"), ("ctrl+l", "clear_log", "清空显示")]
    CSS = """
    Screen { background: $surface; }
    #connection { height: auto; padding: 1 2; background: $panel; }
    #connection Input { width: 1fr; }
    #connection Button { margin-left: 1; }
    #status { height: auto; padding: 0 2; color: $accent; }
    TabPane { padding: 1 2; }
    #form { width: 45%; padding-right: 2; }
    #recipe { width: 55%; }
    Label { margin-top: 1; color: $text-muted; }
    .actions { height: auto; margin-top: 1; }
    Button { margin-right: 1; }
    #preview { height: auto; min-height: 3; padding: 1; background: $panel; }
    RichLog { border: round $primary; }
    #experiments { height: 12; }
    #details { height: 1fr; }
    """

    def __init__(self, root: Path):
        super().__init__()
        self.initial_root = root
        self.project = None
        self.runner = Runner()
        self.busy = False
        self.selected_run = None
        self.runs = []

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="connection"):
            yield Input(str(self.initial_root), placeholder="MotrixLab 仓库目录", id="root")
            yield Button("连接项目", id="connect", variant="primary")
        yield Static("选择本地 MotrixLab 项目以开始", id="status")
        with TabbedContent():
            with TabPane("开发向导", id="development"):
                with VerticalScroll():
                    yield Static(
                        "加载项目 → 接入机器人 → 注册环境 → 创建 Task → 配置预检 → 仿真预览 → 训练",
                        markup=False,
                    )
                    yield Label("第一步：先在顶部加载已 clone 的 MotrixLab 项目")
                    yield Label("创建训练 Task · 目标环境必须已注册；此操作不会创建机器人或环境代码")
                    yield Input(placeholder="新任务目录，例如 my-go2-walk", id="new-name")
                    yield Input(placeholder="已注册环境 ID，例如 go2-walk-flat", id="new-env")
                    yield Select(
                        [(a, a) for a in ("skrl.ppo", "rslrl.ppo", "motrix.fastsac")],
                        value="skrl.ppo",
                        id="new-algo",
                    )
                    yield Static(
                        "创建文件：configs/task/<任务名>/<算法>.yaml；已有文件不会覆盖。", markup=False
                    )
                    yield Button("创建任务配置", id="create-task", variant="primary", disabled=True)
                    yield Label("自定义机器人接入路线")
                    yield Static(
                        "1. 准备 MJCF/URDF 与 meshes\n2. 配置 RobotCfg、基座和默认姿态\n3. 映射执行器、足端和传感器\n4. 注册机器人与环境\n5. 创建 Task 并逐步预览验证",
                        markup=False,
                    )
                    yield Static(
                        "当前向导已提供 Task 创建；模型导入、关节映射和环境代码生成尚待实现。", markup=False
                    )
            with TabPane("配置训练", id="training"):
                with Horizontal():
                    with VerticalScroll(id="form"):
                        yield Label("执行文件 · 使用训练环境中的 mxlab")
                        yield Input("mxlab", id="executable")
                        yield Label("任务 / 算法")
                        yield Select([], id="task", prompt="选择任务")
                        yield Label("并行环境数 · 留空使用任务默认值")
                        yield Input("", placeholder="例如 64", id="num_envs")
                        yield Label("随机种子 · 留空使用默认值")
                        yield Input("", placeholder="例如 42", id="seed")
                        yield Label("高级 Hydra 覆写 · key=value，空格分隔")
                        yield Input("", placeholder="algo.agent.learning_rate=0.001", id="advanced")
                        with Horizontal(classes="actions"):
                            yield Button("预览命令", id="preview-button")
                            yield Button("启动训练", id="start", variant="success", disabled=True)
                        with Horizontal(classes="actions"):
                            yield Button("保存预设", id="save")
                            yield Button("加载预设", id="load")
                        with Horizontal(classes="actions"):
                            yield Button("检查完整配置", id="check-config", disabled=True)
                            yield Button("预览环境", id="view-env", disabled=True)
                        yield Static("先选择任务，再预览执行命令", id="preview", markup=False)
                    yield TextArea(
                        "任务原始配置将在此显示（尚未组合 Hydra defaults）", read_only=True, id="recipe"
                    )
            with TabPane("运行日志", id="monitor"):
                with Horizontal(classes="actions"):
                    yield Button("请求停止", id="stop", variant="warning")
                    yield Button("强制结束", id="kill", variant="error")
                yield Static("尚无运行任务", id="job", markup=False)
                yield RichLog(id="logs", max_lines=3000, wrap=True, markup=False, auto_scroll=True)
            with TabPane("历史实验", id="history"):
                with Horizontal(classes="actions"):
                    yield Button("刷新实验", id="refresh")
                    yield Button("回放选中实验", id="play", variant="primary")
                yield DataTable(id="experiments", cursor_type="row")
                yield TextArea("选择实验查看元数据", read_only=True, id="details")
        yield Footer()

    def on_mount(self):
        self.theme = "textual-dark"
        self.query_one("#experiments", DataTable).add_columns("环境", "算法", "创建时间", "目录")
        if (self.initial_root / "configs/task").is_dir():
            self.connect()

    def status(self, message):
        self.query_one("#status", Static).update(message)

    def connect(self):
        if self.busy:
            raise ValueError("运行期间不能切换项目")
        project = Project(Path(self.query_one("#root", Input).value))
        tasks = project.tasks()
        self.project = project
        self.query_one("#task", Select).set_options([(t, t) for t in tasks])
        executable = (
            project.root / ".venv" / ("Scripts/mxlab.exe" if __import__("os").name == "nt" else "bin/mxlab")
        )
        self.query_one("#executable", Input).value = str(executable) if executable.exists() else "mxlab"
        self.status(f"已连接 · {project.root} · {len(tasks)} 个任务")
        self.refresh_runs()
        for key in ("create-task", "start", "check-config", "view-env"):
            self.query_one(f"#{key}", Button).disabled = False

    @on(Select.Changed, "#task")
    def task_changed(self, event):
        if self.project and event.value is not Select.BLANK:
            self.query_one("#recipe", TextArea).load_text(self.project.task_text(str(event.value)))

    def args(self):
        if not self.project:
            raise ValueError("请先连接项目")
        task = self.query_one("#task", Select).value
        if task is Select.BLANK:
            raise ValueError("请选择任务")
        return command(
            self.query_one("#executable", Input).value,
            str(task),
            {k: self.query_one(f"#{k}", Input).value for k in ("num_envs", "seed")},
            self.query_one("#advanced", Input).value,
        )

    @on(Button.Pressed)
    def pressed(self, event):
        try:
            name = event.button.id
            if name == "connect":
                self.connect()
            elif name in ("start", "preview-button"):
                args = self.args()
                self.query_one("#preview", Static).update(shlex.join(args))
                if name == "start":
                    self.launch(args)
            elif name == "create-task":
                if not self.project or self.busy:
                    raise ValueError("请先加载项目并等待运行结束")
                task = create_task(
                    self.project,
                    self.query_one("#new-name", Input).value,
                    self.query_one("#new-env", Input).value,
                    str(self.query_one("#new-algo", Select).value),
                )
                self.query_one("#task", Select).set_options([(t, t) for t in self.project.tasks()])
                self.query_one("#task", Select).value = task
                self.query_one(TabbedContent).active = "training"
                self.status(f"已创建 {task} · 请先检查完整配置，确认环境已注册")
            elif name == "check-config":
                args = self.args()
                self.launch(args[:2] + ["--cfg", "job", "--resolve"] + args[2:])
            elif name == "view-env":
                if not self.project:
                    raise ValueError("请先加载项目")
                task = self.query_one("#task", Select).value
                if task is Select.BLANK:
                    raise ValueError("请选择任务")
                import yaml

                data = yaml.safe_load(self.project.task_text(str(task)))
                env = data.get("task", {}).get("env")
                if not env:
                    raise ValueError("该配方从其他配置继承环境，请先检查完整配置确认环境 ID")
                self.launch([self.query_one("#executable", Input).value, "view", f"env={env}"])
            elif name in ("stop", "kill"):
                self.runner.stop(force=name == "kill")
            elif name == "refresh":
                self.refresh_runs()
            elif name == "play":
                if not self.selected_run:
                    raise ValueError("请先选择实验")
                self.launch(
                    [self.query_one("#executable", Input).value, "play", f"policy={self.selected_run}"]
                )
            elif name in ("save", "load"):
                self.preset(name)
        except (ValueError, OSError) as error:
            self.notify(str(error), severity="error", timeout=8)

    def launch(self, args):
        if self.busy:
            raise ValueError("请等待当前任务结束")
        self.busy = True
        self.query_one(TabbedContent).active = "monitor"
        self.execute(args, self.project.root)

    @work
    async def execute(self, args, root):
        log = self.query_one("#logs", RichLog)
        log.write("$ " + shlex.join(args))
        self.query_one("#job", Static).update("运行中 · " + shlex.join(args))
        try:
            code = await self.runner.run(args, root, log.write)
            self.query_one("#job", Static).update(f"已结束 · exit={code} · 日志：{self.runner.log_path}")
        except OSError as error:
            self.query_one("#job", Static).update(f"启动失败：{error}")
        finally:
            self.busy = False

    def refresh_runs(self):
        if not self.project:
            raise ValueError("请先连接项目")
        self.runs = self.project.experiments()
        self.selected_run = None
        table = self.query_one("#experiments", DataTable)
        table.clear()
        for index, (path, data) in enumerate(self.runs):
            table.add_row(
                str(data.get("env_name", "—")),
                str(data.get("algo", "—")),
                str(data.get("created_at", "—")),
                str(path.relative_to(self.project.root)),
                key=str(index),
            )

    @on(DataTable.RowSelected, "#experiments")
    def select_run(self, event):
        path, data = self.runs[int(event.row_key.value)]
        self.selected_run = path
        config = path / "task_config.yaml"
        text = json.dumps(data, ensure_ascii=False, indent=2)
        if config.exists():
            text += "\n\n# task_config.yaml\n" + config.read_text()
        self.query_one("#details", TextArea).load_text(text)

    def preset(self, action):
        if not self.project:
            raise ValueError("请先连接项目")
        path = self.project.root / ".motrix-tui/preset.json"
        keys = ("num_envs", "seed", "advanced")
        if action == "save":
            self.args()
            data = {k: self.query_one(f"#{k}", Input).value for k in keys}
            data["task"] = str(self.query_one("#task", Select).value)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            data = json.loads(path.read_text())
            if data["task"] not in self.project.tasks():
                raise ValueError("预设中的任务不存在")
            self.query_one("#task", Select).value = data["task"]
            for key in keys:
                self.query_one(f"#{key}", Input).value = data.get(key, "")
        self.notify("预设已保存" if action == "save" else "预设已加载")

    def action_clear_log(self):
        self.query_one("#logs", RichLog).clear()

    def action_quit(self):
        if self.busy:
            self.notify("任务仍在运行，请先停止；首版退出不支持后台托管。", severity="warning")
        else:
            self.exit()
