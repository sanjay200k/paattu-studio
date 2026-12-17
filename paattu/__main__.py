from .config import setup_console

setup_console()

from .cli import app  # noqa: E402

if __name__ == "__main__":
    app()
