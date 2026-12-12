"""Bounded live output and persistent raw logs for one foreground job."""

import asyncio
import codecs
import os
import signal
from datetime import datetime
from pathlib import Path


class Runner:
    def __init__(self):
        self.process = None
        self.log_path = None

    @property
    def active(self):
        return self.process is not None and self.process.returncode is None

    async def run(self, args, cwd: Path, emit):
        if self.active:
            raise ValueError("已有任务正在运行")
        logs = cwd / ".motrix-tui" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        self.log_path = logs / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".log")
        env = dict(os.environ, PYTHONUNBUFFERED="1", TERM="dumb", NO_COLOR="1")
        self.process = await asyncio.create_subprocess_exec(
            *args,
            cwd=cwd,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=os.name != "nt",
        )
        with self.log_path.open("wb") as log:
            pending = ""
            decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
            while chunk := await self.process.stdout.read(4096):
                log.write(chunk)
                log.flush()
                pending += decoder.decode(chunk).replace("\r", "\n")
                lines = pending.split("\n")
                pending = lines.pop()
                for line in lines:
                    emit(line)
                if len(pending) > 8192:
                    emit(pending)
                    pending = ""
            pending += decoder.decode(b"", final=True)
            if pending:
                emit(pending)
        return await self.process.wait()

    def stop(self, force=False):
        if not self.active:
            return
        if os.name == "nt":
            self.process.kill() if force else self.process.terminate()
        else:
            os.killpg(self.process.pid, signal.SIGKILL if force else signal.SIGINT)
