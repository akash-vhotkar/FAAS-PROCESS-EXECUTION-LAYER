import os
import rollbar
from dotenv import load_dotenv

load_dotenv()

class ErrorLogger:
    def __init__(self):
        self.enabled = False
        access_token = os.getenv("ROLLBAR_ACCESS_TOKEN")
        environment = os.getenv("ROLLBAR_ENVIRONMENT", "production")

        if access_token and access_token != "your_rollbar_access_token_here":
            rollbar.init(
                access_token=access_token,
                environment=environment,
                handler='blocking',
                locals={'enabled': True}
            )
            self.enabled = True

    def log_error(self, exception, extra_data=None):
        if not self.enabled:
            return

        try:
            rollbar.report_exc_info(extra_data=extra_data)
        except Exception:
            pass

    def log_message(self, message, level='error', extra_data=None):
        if not self.enabled:
            return

        try:
            rollbar.report_message(message, level=level, extra_data=extra_data)
        except Exception:
            pass

error_logger = ErrorLogger()
