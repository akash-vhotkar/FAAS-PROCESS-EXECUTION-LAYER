import asyncio
from datetime import datetime


class CleanupManager:
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator
        self.cleanup_interval = 60
        self.idle_timeout = 60 
        self.running = False

    async def start(self):
        self.running = True
        asyncio.create_task(self._cleanup_loop())

    async def stop(self):
        self.running = False

    async def _cleanup_loop(self):
        while self.running:
            await asyncio.sleep(self.cleanup_interval)
            self._cleanup_idle_workers()

    def _cleanup_idle_workers(self):
        now = datetime.now()

        for function_id, worker_ids in list(self.orchestrator.worker_by_function.items()):
            if function_id not in self.orchestrator.functions:
                continue

            config = self.orchestrator.functions[function_id]

            non_idle_workers = []
            idle_workers = []

            for worker_id in list(worker_ids):
                worker = self.orchestrator.workers.get(worker_id)
                if not worker:
                    continue

                idle_seconds = (now - worker.last_used).total_seconds()

                if worker.status == "ready" and idle_seconds > self.idle_timeout:
                    idle_workers.append((worker_id, idle_seconds))
                else:
                    non_idle_workers.append(worker_id)

            if len(non_idle_workers) >= config.min_workers:
                for worker_id, _ in idle_workers:
                    self.orchestrator._terminate_worker(worker_id)
