# ФАЙЛ НЕОБХОДИМ ДЛЯ ЗАПУСКА НА WINDOWS всвязи с механизмом работы асинхронного ввода-вывода в Python на Windows

import asyncio
import sys

import uvicorn


def main():
    config = uvicorn.Config(
        "backend.main:app",
        host="127.0.0.1",
        port=8000,
        loop="asyncio",
    )

    server = uvicorn.Server(config)

    if sys.platform == "win32":
        with asyncio.Runner(
            loop_factory=asyncio.SelectorEventLoop
        ) as runner:
            runner.run(server.serve())
    else:
        server.run()


if __name__ == "__main__":
    main()

