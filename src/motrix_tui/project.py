"""Filesystem adapters: never import the user's simulation environment."""

import json
import shlex
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class Project:
    root: Path

    def __post_init__(self):
        self.root = self.root.expanduser().resolve()
        if not (self.root / "configs" / "task").is_dir():
            raise ValueError("请选择包含 configs/task 的 MotrixLab 仓库")

    def tasks(self):
        base = self.root / "configs/task"
        return sorted(str(p.relative_to(base).with_suffix("")) for p in base.rglob("*.yaml"))

    def task_text(self, name):
        if name not in self.tasks():
            raise ValueError("未知任务")
        return (self.root / "configs/task" / f"{name}.yaml").read_text()

    def experiments(self):
        result = []
        for path in sorted((self.root / "runs").glob("**/metadata.json"), reverse=True):
            try:
                data = json.loads(path.read_text())
                result.append((path.parent, data))
            except (OSError, ValueError):
                continue
        return result


def overrides(text):
    values = shlex.split(text)
    for value in values:
        if "=" not in value or value.startswith("-") or not value.split("=", 1)[0]:
            raise ValueError(f"参数必须是 key=value：{value}")
    return values


def command(executable, task, fields, advanced=""):
    args = [str(Path(executable).expanduser()), "train", f"task={task}"]
    for key, value in fields.items():
        if not value.strip():
            continue
        parsed = yaml.safe_load(value)
        if key in ("num_envs", "seed"):
            if type(parsed) is not int or (key == "num_envs" and parsed <= 0):
                raise ValueError(f"{key} 必须是整数" + ("且大于 0" if key == "num_envs" else ""))
        args.append(f"{key}={value}")
    return args + overrides(advanced)


def create_task(project, name, env_id, algorithm):
    """Create a new recipe for an already registered environment, without overwrites."""
    import re

    if not re.fullmatch(r"[a-z][a-z0-9_-]*", name):
        raise ValueError("任务名仅支持小写字母、数字、连字符和下划线，以字母开头")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", env_id):
        raise ValueError("请填写有效的已注册环境 ID")
    providers = {
        "skrl.ppo": ("skrl", "ppo"),
        "rslrl.ppo": ("rslrl", "ppo"),
        "motrix.fastsac": ("motrix", "fastsac"),
    }
    if algorithm not in providers:
        raise ValueError("不支持的算法")
    provider, algo = providers[algorithm]
    path = project.root / "configs/task" / name / f"{algorithm}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "defaults": [{"/algo_base@algo": algorithm}, "_self_"],
        "task": {"env": env_id, "rllib": provider, "algo": algo, "train_backend": None},
        "num_envs": 64,
        "play_num_envs": 1,
        "seed": 42,
    }
    with path.open("x") as file:
        file.write("# @package _global_\n" + yaml.safe_dump(data, sort_keys=False))
    return f"{name}/{algorithm}"
