"""Entry point: python -m workforce_api."""

import uvicorn

from workforce_api.app import create_app
from workforce_api.settings import Settings


def main() -> None:
    settings = Settings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
