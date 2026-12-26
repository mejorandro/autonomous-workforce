"""Entry point: python -m workforce_api."""

import sys

import uvicorn
from pydantic import ValidationError

from workforce_api.app import create_app
from workforce_api.settings import Settings, describe_errors


def main() -> None:
    try:
        settings = Settings()
    except ValidationError as error:
        sys.exit(f"Invalid configuration:\n{describe_errors(error)}")
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
