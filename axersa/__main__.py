"""CLI entry point."""

import uvicorn

from axersa.config import Settings


def main() -> None:
    settings = Settings.from_env()
    uvicorn.run(
        "axersa.api:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
