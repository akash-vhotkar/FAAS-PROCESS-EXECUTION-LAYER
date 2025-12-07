import os
import sys
import json
import asyncio
import importlib.util
import traceback
import resource
from typing import Callable
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import uvicorn


class RuntimeHost:
    def __init__(self):
        self.function_path = os.environ.get('FUNCTION_PATH')
        self.runtime_port = int(os.environ.get('RUNTIME_PORT', 8080))
        self.timeout = int(os.environ.get('TIMEOUT', 30))
        self.max_memory_mb = int(os.environ.get('MAX_MEMORY_MB', 512))
        self.user_function: Callable = None
        self.function_module = None
        self.app = FastAPI(title="FaaS Runtime Host")
        self.invocation_count = 0
        self.started_at = datetime.now()
        self._setup_routes()
        self._setup_resource_limits()

    def _setup_resource_limits(self):
        try:
            max_memory_bytes = self.max_memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (max_memory_bytes, max_memory_bytes))
            resource.setrlimit(resource.RLIMIT_CPU, (self.timeout * 2, self.timeout * 2))
        except Exception:
            pass

    def _load_user_function(self):
        if not self.function_path:
            raise ValueError("FUNCTION_PATH environment variable not set")

        function_path = Path(self.function_path)

        if not function_path.exists():
            raise FileNotFoundError(f"Function module not found: {self.function_path}")

        if not function_path.is_file():
            raise ValueError(f"FUNCTION_PATH must be a file: {self.function_path}")

        try:
            spec = importlib.util.spec_from_file_location("user_function", self.function_path)
            if spec is None or spec.loader is None:
                raise ImportError(f"Could not load module spec from {self.function_path}")

            module = importlib.util.module_from_spec(spec)
            sys.modules["user_function"] = module
            spec.loader.exec_module(module)

            if not hasattr(module, 'handle'):
                raise AttributeError(
                    f"User module must define a 'handle' function. "
                    f"Available: {dir(module)}"
                )

            self.user_function = module.handle
            self.function_module = module

            if not callable(self.user_function):
                raise TypeError("'handle' must be a callable function")

        except Exception:
            raise

    def _setup_routes(self):
        @self.app.post("/invoke")
        async def invoke(request: Request):
            return await self._invoke_handler(request)

        @self.app.get("/health")
        async def health():
            return {
                "status": "healthy",
                "uptime_seconds": (datetime.now() - self.started_at).total_seconds(),
                "invocation_count": self.invocation_count,
                "function_loaded": self.user_function is not None
            }

        @self.app.get("/stats")
        async def stats():
            return {
                "invocation_count": self.invocation_count,
                "started_at": self.started_at.isoformat(),
                "uptime_seconds": (datetime.now() - self.started_at).total_seconds(),
                "function_path": self.function_path,
                "timeout": self.timeout,
                "max_memory_mb": self.max_memory_mb
            }

    async def _invoke_handler(self, request: Request):
        start_time = datetime.now()

        try:
            try:
                body = await request.json()
            except json.JSONDecodeError:
                body_bytes = await request.body()
                if body_bytes:
                    body = {"raw": body_bytes.decode('utf-8')}
                else:
                    body = {}

            try:
                if asyncio.iscoroutinefunction(self.user_function):
                    result = await asyncio.wait_for(
                        self.user_function(body),
                        timeout=self.timeout
                    )
                else:
                    loop = asyncio.get_event_loop()
                    result = await asyncio.wait_for(
                        loop.run_in_executor(None, self.user_function, body),
                        timeout=self.timeout
                    )

            except asyncio.TimeoutError:
                elapsed = (datetime.now() - start_time).total_seconds()
                raise HTTPException(
                    status_code=504,
                    detail=f"Function execution timeout after {elapsed:.2f}s (limit: {self.timeout}s)"
                )

            self.invocation_count += 1
            elapsed = (datetime.now() - start_time).total_seconds()

            return JSONResponse(
                content={
                    "success": True,
                    "result": result,
                    "metadata": {
                        "invocation_id": self.invocation_count,
                        "execution_time_ms": elapsed * 1000
                    }
                }
            )

        except HTTPException:
            raise

        except Exception as e:
            elapsed = (datetime.now() - start_time).total_seconds()

            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "error": {
                        "type": type(e).__name__,
                        "message": str(e),
                        "traceback": traceback.format_exc()
                    },
                    "metadata": {
                        "execution_time_ms": elapsed * 1000
                    }
                }
            )

    def start(self):
        self._load_user_function()
        uvicorn.run(
            self.app,
            host="0.0.0.0",
            port=self.runtime_port,
            log_level="info",
            access_log=True
        )


def main():
    try:
        runtime = RuntimeHost()
        runtime.start()
    except KeyboardInterrupt:
        pass
    except Exception:
        sys.exit(1)


if __name__ == "__main__":
    main()
