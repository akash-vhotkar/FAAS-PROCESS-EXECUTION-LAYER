import signal
import httpx
from typing import Dict
from pathlib import Path
from datetime import datetime
import time

from .models import FunctionConfig
from .worker_manager import WorkerManager
from .cleanup_manager import CleanupManager
from logger.index import error_logger
from monitoring.prometheus.index import prometheus_metrics


class Orchestrator:
    def __init__(self, base_port: int = 9000):
        self.functions: Dict[str, FunctionConfig] = {}
        self.worker_manager = WorkerManager(base_port)
        self.prometheus = prometheus_metrics
        self.cleanup_manager = CleanupManager(self)
        self._cleanup_started = False
        self._setup_signal_handlers()

    def _setup_signal_handlers(self):
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, _signum, _frame):
        self.shutdown()
        exit(0)

    def register_function(self, function_id: str, code_path: str, **kwargs) -> FunctionConfig:
        code_path_obj = Path(code_path)
        if not code_path_obj.exists():
            raise FileNotFoundError(f"Function code not found: {code_path}")

        import time
        timestamp_ms = int(time.time() * 1000)
        unique_function_id = f"{function_id}-{timestamp_ms}"

        config = FunctionConfig(
            function_id=unique_function_id,
            code_path=str(code_path_obj.absolute()),
            **kwargs
        )

        self.functions[unique_function_id] = config
        self.worker_manager.worker_by_function[unique_function_id] = []
        return config

    async def invoke_function(
        self,
        function_id: str,
        body: dict
    ) -> dict:
        if not self._cleanup_started:
            await self.cleanup_manager.start()
            self._cleanup_started = True

        if function_id not in self.functions:
            return {
                "success": False,
                "error": f"Function not found: {function_id}"
            }

        worker = self.worker_manager.get_available_worker(function_id)

        if not worker:
            self.prometheus.record_cold_start(function_id)

            worker = self.worker_manager.spawn_worker(self.functions[function_id])
            ready = await self.worker_manager.wait_for_worker_ready(worker)

            if not ready:
                return {
                    "success": False,
                    "error": "Failed to start worker"
                }
        else:
            self.prometheus.record_warm_start(function_id)

        worker.status = "busy"
        worker.last_used = datetime.now()
        try:
            invoke_start = datetime.now()
            url = f"http://localhost:{worker.port}/invoke"
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    url,
                    json=body,
                    timeout=self.functions[function_id].timeout + 5
                )
                result = response.json()

            invoke_duration = (datetime.now() - invoke_start).total_seconds()

            worker.invocation_count += 1
            worker.status = "ready"

            self.prometheus.observe_function_duration(function_id, invoke_duration)
            self.prometheus.record_worker_invocation(function_id, worker.worker_id)
            self.prometheus.set_total_workers(len(self.worker_manager.workers))

            result["worker_id"] = worker.worker_id
            return result

        except Exception as e:
            worker.status = "failed"
            self.prometheus.record_function_error(function_id, type(e).__name__)
            error_logger.log_error(e, extra_data={
                "function_id": function_id,
                "worker_id": worker.worker_id
            })
            return {
                "success": False,
                "error": f"Invocation failed: {str(e)}",
                "worker_id": worker.worker_id
            }

    def shutdown(self):
        self.worker_manager.shutdown_all()
    
    @property
    def worker_by_function(self):
        return self.worker_manager.worker_by_function

    @property
    def workers(self):
        return self.worker_manager.workers

    def _terminate_worker(self, worker_id: str):
        self.worker_manager.terminate_worker(worker_id)
