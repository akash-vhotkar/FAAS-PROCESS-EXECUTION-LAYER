import os
import subprocess
import time
import asyncio
import httpx
from typing import Optional, Dict, List
from .models import Worker, FunctionConfig


class WorkerManager:
    def __init__(self, base_port: int = 9000):
        self.base_port = base_port
        self.next_port = base_port
        self.workers: Dict[str, Worker] = {}
        self.worker_by_function: Dict[str, List[str]] = {}

    def _get_next_port(self) -> int:
        port = self.next_port
        self.next_port += 1
        return port

    def spawn_worker(self, function_config: FunctionConfig) -> Worker:
        port = self._get_next_port()
        worker_id = f"{function_config.function_id}-{int(time.time() * 1000)}"

        env = os.environ.copy()
        env.update({
            'FUNCTION_PATH': function_config.code_path,
            'RUNTIME_PORT': str(port),
            'TIMEOUT': str(function_config.timeout),
            'MAX_MEMORY_MB': str(function_config.memory_mb),
        })

        process = subprocess.Popen(
            ['python', 'runtime_host.py'],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=os.getcwd()
        )

        worker = Worker(
            worker_id=worker_id,
            function_id=function_config.function_id,
            pid=process.pid,
            port=port,
            process=process
        )

        self.workers[worker_id] = worker
        if function_config.function_id not in self.worker_by_function:
            self.worker_by_function[function_config.function_id] = []
        self.worker_by_function[function_config.function_id].append(worker_id)

        return worker

    async def wait_for_worker_ready(self, worker: Worker, max_wait: int = 10) -> bool:
        start = time.time()
        url = f"http://localhost:{worker.port}/health"

        async with httpx.AsyncClient() as client:
            while time.time() - start < max_wait:
                try:
                    response = await client.get(url, timeout=1.0)
                    if response.status_code == 200:
                        worker.status = "ready"
                        return True
                except (httpx.RequestError, httpx.TimeoutException):
                    await asyncio.sleep(0.5)

        worker.status = "failed"
        return False

    def get_available_worker(self, function_id: str) -> Optional[Worker]:
        worker_ids = self.worker_by_function.get(function_id, [])

        for worker_id in worker_ids:
            worker = self.workers.get(worker_id)
            if worker and worker.status == "ready":
                return worker

        return None

    def terminate_worker(self, worker_id: str):
        worker = self.workers.get(worker_id)
        if not worker:
            return
        try:
            worker.process.terminate()
            worker.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            worker.process.kill()
            worker.process.wait()

        del self.workers[worker_id]
        self.worker_by_function[worker.function_id].remove(worker_id)

    def shutdown_all(self):
        for worker_id in list(self.workers.keys()):
            self.terminate_worker(worker_id)
