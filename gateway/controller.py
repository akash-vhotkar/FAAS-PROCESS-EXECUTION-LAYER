from datetime import datetime
from typing import Dict, Any
from orchestrator.index import Orchestrator
from monitoring.prometheus.index import prometheus_metrics


class GatewayController:

    def __init__(self, orchestrator: Orchestrator):
        self.orchestrator = orchestrator
        self.prometheus = prometheus_metrics

        self.prometheus.set_gateway_info({
            "version": "1.0.0",
            "service": "AryaXAI FaaS Platform"
        })

    async def invoke_function(
        self,
        function_id: str,
        body: dict
    ) -> Dict[str, Any]:
        start_time = datetime.now()

        result = await self.orchestrator.invoke_function(
            function_id,
            body
        )

        status_code = 200 if result.get("success") else 500
        duration = (datetime.now() - start_time).total_seconds()

        self.prometheus.record_http_request("POST", "/invoke", status_code)
        self.prometheus.observe_http_duration("POST", "/invoke", duration)
        self.prometheus.record_function_invocation(
            function_id,
            "success" if result.get("success") else "error"
        )

        if not result.get("success"):
            self.prometheus.record_function_error(function_id, "invocation_error")

        return result

    def get_function(self, function_id: str) -> Dict[str, Any]:
        config = self.orchestrator.functions.get(function_id)

        if not config:
            raise ValueError(f"Function not found: {function_id}")

        workers = self.orchestrator.worker_by_function.get(function_id, [])

        return {
            "function_id": config.function_id,
            "code_path": config.code_path,
            "runtime": config.runtime,
            "timeout": config.timeout,
            "memory_mb": config.memory_mb,
            "min_workers": config.min_workers,
            "max_workers": config.max_workers,
            "active_workers": len(workers),
            "created_at": config.created_at.isoformat()
        }


