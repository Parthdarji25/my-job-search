"""Send one harmless report, to see that Sentry is set up: python -m app.jobs.report_test"""

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.monitoring import finish_reports, report, start_monitoring


def main() -> int:
    settings = get_settings()
    configure_logging(json=settings.env != "development")
    if not settings.sentry_dsn.get_secret_value():
        print("SENTRY_DSN is not set. Crashes are written to the log only.")
        return 1
    start_monitoring(settings)
    try:
        raise RuntimeError(settings.app_name)
    except RuntimeError as error:
        report("report test", error)
    finish_reports()
    print("Sent. In about a minute Sentry shows a RuntimeError, without its message.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
