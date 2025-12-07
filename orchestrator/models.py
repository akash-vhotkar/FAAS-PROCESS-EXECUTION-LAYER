from dataclasses import dataclass, field
from datetime import datetime
import subprocess


@dataclass
class FunctionConfig:
    function_id: str
    code_path: str
    runtime: str = "python3"
    timeout: int = 30
    memory_mb: int = 512
    min_workers: int = 0
    max_workers: int = 10
    created_at: datetime = field(default_factory=datetime.now)

@dataclass
class Worker:
    worker_id: str
    function_id: str
    pid: int
    port: int
    process: subprocess.Popen
    status: str = "starting"
    started_at: datetime = field(default_factory=datetime.now)
    last_used: datetime = field(default_factory=datetime.now)
    invocation_count: int = 0
