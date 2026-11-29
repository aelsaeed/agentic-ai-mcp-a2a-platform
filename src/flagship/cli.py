"""Cross-platform development, demo, evaluation, and benchmark commands."""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import cast

import httpx
import uvicorn

from flagship.contracts import Answer
from flagship.observability import Telemetry, configure_logging
from flagship.runtime import ROLES, config, running, service
from flagship.security import Service
from flagship.settings import DEFAULT_URLS, Settings

DEFAULT_PROMPT = "Show my balance, the status of PM-1001, and the card replacement policy"


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="flagship", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("up", help="Run all five HTTP services on loopback")
    serve = commands.add_parser("serve", help="Run one independently deployed service")
    serve.add_argument("role", choices=ROLES)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int)
    demo = commands.add_parser("demo", help="Ask the running gateway a question")
    demo.add_argument("--url", default=DEFAULT_URLS["gateway"])
    demo.add_argument("--prompt", default=DEFAULT_PROMPT)
    demo.add_argument("--timeout-ms", type=int)
    evaluation = commands.add_parser("evaluate", help="Run the golden scenarios over TCP")
    evaluation.add_argument(
        "--dataset", type=Path, default=Path("evaluations/datasets/golden-v1.jsonl")
    )
    evaluation.add_argument("--thresholds", type=Path, default=Path("evaluations/thresholds.json"))
    evaluation.add_argument("--output", type=Path, default=Path(".flagship/evaluation"))
    evaluation.add_argument("--mode", choices=["offline", "openai"], default="offline")
    benchmark = commands.add_parser("benchmark", help="Measure latency and throughput over TCP")
    benchmark.add_argument("--url")
    benchmark.add_argument("--requests", type=int, default=100)
    benchmark.add_argument("--concurrency", type=int, default=12)
    benchmark.add_argument("--output", type=Path, default=Path(".flagship/benchmark"))
    return cli


async def up(settings: Settings) -> None:
    async with running(settings):
        print(f"Ready on {settings.urls['gateway']} (Ctrl+C to stop)", flush=True)
        await asyncio.Event().wait()


async def demonstration(args: argparse.Namespace) -> int:
    token = os.getenv("FLAGSHIP_CLIENT_TOKEN", "demo-alex")
    async with httpx.AsyncClient(trust_env=False, timeout=16) as client:
        response = await client.post(
            f"{args.url.rstrip('/')}/v1/ask",
            headers={"authorization": f"Bearer {token}"},
            json={"prompt": args.prompt, "timeout_ms": args.timeout_ms},
        )
        if not response.is_success:
            print(json.dumps(response.json(), indent=2))
            return 1
        answer = Answer.model_validate(response.json())
        print(answer.model_dump_json(indent=2))
        return int(answer.status in {"failed", "denied"})


def main() -> int:
    args = parser().parse_args()
    configure_logging()
    try:
        if args.command == "demo":
            return asyncio.run(demonstration(args))
        settings = Settings.from_env()
        if args.command == "up":
            asyncio.run(up(settings))
        elif args.command == "serve":
            role = cast(Service, args.role)
            port = args.port or int(DEFAULT_URLS[role].rsplit(":", 1)[1])
            if settings.faults and args.host != "127.0.0.1":
                raise ValueError("Fault-enabled services must bind only to 127.0.0.1")
            app = service(role, settings, Telemetry(role))
            uvicorn.Server(config(app, args.host, port)).run()
        elif args.command == "evaluate":
            from flagship.evaluation import evaluate_cli

            return asyncio.run(evaluate_cli(args, settings))
        elif args.command == "benchmark":
            from flagship.benchmark import benchmark_cli

            return asyncio.run(benchmark_cli(args, settings))
    except KeyboardInterrupt:
        return 130
    except (httpx.HTTPError, OSError) as error:
        print(
            f"Command failed ({type(error).__name__}). Check the service and local configuration.",
            file=sys.stderr,
        )
        return 1
    return 0
