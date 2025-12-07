from typing import Dict, Any
from orchestrator.index import Orchestrator
from monitoring.prometheus.index import prometheus_metrics


class RegisterController:
    def __init__(self, orchestrator: Orchestrator):
        self.orchestrator = orchestrator
        self.prometheus = prometheus_metrics
    async def register_function(
        self,
        function_id: str,
        code_path: str,
        timeout: int = 30,
        memory_mb: int = 512,
        min_workers: int = 0,
        max_workers: int = 10
    ) -> Dict[str, Any]:
        if not function_id or not code_path:
            raise ValueError("Missing required fields: function_id, code_path")
        config = self.orchestrator.register_function(
            function_id=function_id,
            code_path=code_path,
            timeout=timeout,
            memory_mb=memory_mb,
            min_workers=min_workers,
            max_workers=max_workers
        )
        self.prometheus.set_registered_functions(len(self.orchestrator.functions))
        return {
            "success": True,
            "function_id": config.function_id,
            "message": "Function registered successfully"
        }
