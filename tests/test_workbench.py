import asyncio
import json
import sys

import pytest
from textual.widgets import Input, Select, Static, TabbedContent

from motrix_tui.app import Workbench
from motrix_tui.project import Project, command
from motrix_tui.runner import Runner


@pytest.fixture
def project(tmp_path):
    task = tmp_path / "configs/task/go1/test.yaml"
    task.parent.mkdir(parents=True)
    task.write_text("defaults: []\n")
    run = tmp_path / "runs/go1/run1"
    run.mkdir(parents=True)
    (run / "metadata.json").write_text(json.dumps({"env_name": "go1", "algo": "test"}))
    return tmp_path


def test_discovery_and_arguments(project):
    adapter = Project(project)
    assert adapter.tasks() == ["go1/test"]
    assert len(adapter.experiments()) == 1
    args = command("/some path/mxlab", "go1/test", {"num_envs": "64"}, 'label="a b"')
    assert args == ["/some path/mxlab", "train", "task=go1/test", "num_envs=64", "label=a b"]
    with pytest.raises(ValueError):
        command("mxlab", "x", {"num_envs": "-1"})


async def test_output_and_exit(tmp_path):
    runner = Runner()
    lines = []
    code = await runner.run(
        [sys.executable, "-c", "import sys; print('ready'); sys.exit(3)"], tmp_path, lines.append
    )
    assert code == 3
    assert "ready" in lines
    assert "ready" in runner.log_path.read_text()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX process-group interrupt")
async def test_stop(tmp_path):
    runner = Runner()
    ready = asyncio.Event()
    job = asyncio.create_task(
        runner.run(
            [sys.executable, "-u", "-c", "import time; print('ready'); time.sleep(60)"],
            tmp_path,
            lambda line: ready.set(),
        )
    )
    await asyncio.wait_for(ready.wait(), 5)
    runner.stop()
    assert await asyncio.wait_for(job, 5) != 0
    assert not runner.active


async def test_ui_preview_and_preset(project):
    app = Workbench(project)
    async with app.run_test(size=(140, 45)) as pilot:
        app.query_one(TabbedContent).active = "training"
        app.query_one("#task", Select).value = "go1/test"
        app.query_one("#num_envs", Input).value = "32"
        await pilot.pause()
        await pilot.click("#preview-button")
        assert "num_envs=32" in str(app.query_one("#preview", Static).render())
        app.preset("save")
        app.query_one("#num_envs", Input).value = "1"
        app.preset("load")
        assert app.query_one("#num_envs", Input).value == "32"
        assert app.query_one("#experiments").row_count == 1


async def test_ui_launch_streams_logs_and_blocks_quit(project):
    app = Workbench(project)
    async with app.run_test(size=(140, 45)) as pilot:
        app.launch([sys.executable, "-u", "-c", "import time; print('training ready'); time.sleep(0.3)"])
        app.action_quit()
        assert app.busy
        for _ in range(30):
            await pilot.pause(0.05)
            if not app.busy:
                break
        assert not app.busy
        assert "exit=0" in str(app.query_one("#job", Static).render())
        assert "training ready" in app.runner.log_path.read_text()


def test_create_task_preserves_existing_files(project):
    import yaml

    from motrix_tui.project import create_task

    adapter = Project(project)
    name = create_task(adapter, "my-robot", "go2-walk-flat", "rslrl.ppo")
    data = yaml.safe_load(adapter.task_text(name))
    assert data["task"]["env"] == "go2-walk-flat"
    assert data["defaults"][0] == {"/algo_base@algo": "rslrl.ppo"}
    with pytest.raises(FileExistsError):
        create_task(adapter, "my-robot", "other", "rslrl.ppo")
    with pytest.raises(ValueError):
        create_task(adapter, "../escape", "go2", "skrl.ppo")


async def test_development_requires_project(tmp_path):
    from textual.widgets import Button

    app = Workbench(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.project is None
        assert app.query_one("#create-task", Button).disabled
        assert app.query_one("#start", Button).disabled
