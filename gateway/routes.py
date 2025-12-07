from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse, Response
from typing import TYPE_CHECKING
from monitoring.prometheus.index import generate_latest, CONTENT_TYPE_LATEST

if TYPE_CHECKING:
    from .index import APIGateway


def setup_routes(gateway: 'APIGateway'):

    @gateway.app.post("/invoke/{function_id}")
    async def invoke_function(function_id: str, request: Request):
        try:
            try:
                body = await request.json()
            except Exception:
                body = {}

            result = await gateway.controller.invoke_function(
                function_id=function_id,
                body=body
            )

            return JSONResponse(content=result)
        except Exception as e:
            from logger.index import error_logger
            error_logger.log_error(e, extra_data={
                "function_id": function_id,
                "endpoint": "invoke"
            })
            raise HTTPException(status_code=500, detail=str(e))

    @gateway.app.post("/functions")
    async def register_function(request: Request):
        try:
            data = await request.json()

            result = await gateway.register_controller.register_function(
                function_id=data.get('function_id'),
                code_path=data.get('code_path'),
                timeout=data.get('timeout', 30),
                memory_mb=data.get('memory_mb', 512),
                min_workers=data.get('min_workers', 0),
                max_workers=data.get('max_workers', 10)
            )

            return result
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except Exception as e:
            from logger.index import error_logger
            error_logger.log_error(e, extra_data={
                "function_id": data.get('function_id'),
                "endpoint": "register_function"
            })
            raise HTTPException(status_code=500, detail=str(e))

    @gateway.app.get("/functions/{function_id}")
    async def get_function(function_id: str):
        try:
            result = gateway.controller.get_function(function_id)
            return result
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except Exception as e:
            from logger.index import error_logger
            error_logger.log_error(e, extra_data={
                "function_id": function_id,
                "endpoint": "get_function"
            })
            raise HTTPException(status_code=500, detail=str(e))

    @gateway.app.get("/metrics")
    async def prometheus_metrics():
        try:
            return Response(
                content=generate_latest(),
                media_type=CONTENT_TYPE_LATEST
            )
        except Exception as e:
            from logger.index import error_logger
            error_logger.log_error(e, extra_data={
                "endpoint": "prometheus_metrics"
            })
            raise HTTPException(status_code=500, detail=str(e))
