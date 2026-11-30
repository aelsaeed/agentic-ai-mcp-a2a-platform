"""Cross-platform development, demo, evaluation, and benchmark commands."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import cast

import httpx
import uvicorn
from pydantic import ValidationError

from flagship.contracts import Answer
from flagship.fixtures import PRIMARY_ALIAS
from flagship.observability import Telemetry, configure_logging
from flagship.runtime import ROLES, config, running, service
from flagship.security import Service, client_token, generate_credentials
from flagship.settings import DEFAULT_URLS, Settings

DEFAULT_PROMPT = "Show my balance, the status of PM-1001, and the card replacement policy"
PACKAGE = Path(__file__).resolve().parent
MAPPING_FIELDS = frozenset(
    {"urls", "outgoing", "incoming", "customer_digests", "outcomes", "minimum", "facts"}
)


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="harbor", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    local = commands.add_parser("up", help="Run all five HTTP services on loopback")
    local.add_argument("--demo", action="store_true", help="Explicitly enable isolated demo mode")
    keys = commands.add_parser("keys", help="Generate local secured deployment credentials")
    keys.add_argument("--directory", type=Path, default=Path(".flagship/identity"))
    serve = commands.add_parser("serve", help="Run one independently deployed service")
    serve.add_argument("role", choices=ROLES)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int)
    demo = commands.add_parser("demo", help="Ask the running gateway a question")
    demo.add_argument("--url", default=DEFAULT_URLS["gateway"])
    demo.add_argument("--prompt", default=DEFAULT_PROMPT)
    demo.add_argument("--timeout-ms", type=int)
    demo.add_argument("--credentials", type=Path)
    demo.add_argument("--demo", action="store_true")
    evaluation = commands.add_parser("evaluate", help="Run the golden scenarios over TCP")
    evaluation.add_argument("--dataset", type=Path)
    evaluation.add_argument(
        "--split", choices=["development", "validation", "heldout"], default="development"
    )
    evaluation.add_argument("--manifest", type=Path)
    evaluation.add_argument("--thresholds", type=Path)
    evaluation.add_argument("--output", type=Path, default=Path(".flagship/evaluation"))
    evaluation.add_argument("--mode", choices=["offline", "openai"], default="offline")
    evaluation.add_argument("--repeat", type=int, default=1, help="Repeat runs (1-10)")
    benchmark = commands.add_parser("benchmark", help="Measure latency and throughput over TCP")
    benchmark.add_argument("--url")
    benchmark.add_argument("--requests", type=int, default=100)
    benchmark.add_argument("--concurrency", type=int, default=12)
    benchmark.add_argument("--repetitions", type=int, default=5)
    benchmark.add_argument("--warmups", type=int, default=5)
    benchmark.add_argument("--rate", type=float, action="append", default=[])
    benchmark.add_argument("--docker-project")
    benchmark.add_argument("--hardware-label")
    benchmark.add_argument("--prometheus-url")
    benchmark.add_argument("--credentials", type=Path)
    benchmark.add_argument("--ops-token-file", type=Path)
    benchmark.add_argument("--output", type=Path, default=Path(".flagship/benchmark"))
    return cli


async def up(settings: Settings) -> None:
    async with running(settings):
        print(f"Ready on {settings.urls['gateway']} (Ctrl+C to stop)", flush=True)
        await asyncio.Event().wait()


async def demonstration(args: argparse.Namespace) -> int:
    token = PRIMARY_ALIAS if args.demo else client_token(args.credentials)
    async with httpx.AsyncClient(trust_env=False, timeout=31) as client:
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


def safe_reason(error: ValueError) -> str:
    """Explain a rejected input without echoing values, which may include credentials."""
    if isinstance(error, ValidationError):
        fields = set()
        for item in error.errors(include_input=False, include_context=False, include_url=False):
            # Extra field names and dictionary keys are user input as well.
            loc = item["loc"][:-1] if item["type"] == "extra_forbidden" else item["loc"]
            parts = []
            for part in loc:
                parts.append(str(part))
                if part in MAPPING_FIELDS:
                    break
            fields.add(".".join(parts) or "input")
        return "Check these fields: " + ", ".join(sorted(fields)[:8]) + "."
    if isinstance(error, json.JSONDecodeError):
        return f"Malformed JSON at line {error.lineno}, column {error.colno}."
    # Harbor raises plain ValueErrors with fixed, value-free messages. Messages from
    # libraries can quote their input, so they are reduced to the exception type.
    frame = error.__traceback__
    while frame is not None and frame.tb_next is not None:
        frame = frame.tb_next
    origin = Path(frame.tb_frame.f_code.co_filename) if frame else None
    if type(error) is not ValueError or origin is None or PACKAGE not in origin.parents:
        return f"Rejected by a dependency ({type(error).__name__})."
    message = str(error).splitlines()[0] if str(error) else "Invalid value"
    return message if message.endswith(".") else message + "."


def main() -> int:
    args = parser().parse_args()
    configure_logging()
    try:
        if args.command == "demo":
            return asyncio.run(demonstration(args))
        if args.command == "keys":
            generate_credentials(args.directory)
            print(f"Generated distinct service credentials in {args.directory}")
            return 0
        settings = Settings.from_env("demo" if getattr(args, "demo", False) else None)
        if args.command == "up":
            asyncio.run(up(settings))
        elif args.command == "serve":
            role = cast(Service, args.role)
            port = args.port or int(DEFAULT_URLS[role].rsplit(":", 1)[1])
            if settings.mode == "demo" and args.host not in {"127.0.0.1", "::1"}:
                raise ValueError("Demo services must bind to a loopback address")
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
    except ValueError as error:
        print(f"Invalid Harbor input or configuration. {safe_reason(error)}", file=sys.stderr)
        return 2
    except (httpx.HTTPError, OSError) as error:
        print(
            f"Command failed ({type(error).__name__}). Check the service and local configuration.",
            file=sys.stderr,
        )
        return 1
    return 0
