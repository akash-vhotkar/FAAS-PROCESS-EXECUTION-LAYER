from fastapi import FastAPI
import uvicorn
from orchestrator.index import Orchestrator
from monitoring.prometheus.metrics import setup_metrics
from .controller import GatewayController
from .register_controller import RegisterController
from .routes import setup_routes


class APIGateway:
    def __init__(self, orchestrator: Orchestrator):
        self.orchestrator = orchestrator
        self.app = FastAPI(
            title="AryaXAI FaaS Platform",
            description="Lightweight Function-as-a-Service Platform",
            version="1.0.0"
        )
        self.controller = GatewayController(orchestrator)
        self.register_controller = RegisterController(orchestrator)
        setup_routes(self)
        setup_metrics(self.app)

    def start(self, host: str = "0.0.0.0", port: int = 8000):
        uvicorn.run(
            self.app,
            host=host,
            port=port,
            log_level="info"
        )


orchestrator = Orchestrator(base_port=9000)
gateway = APIGateway(orchestrator)
app = gateway.app


def main():
    gateway.start()


if __name__ == "__main__":
    main()
