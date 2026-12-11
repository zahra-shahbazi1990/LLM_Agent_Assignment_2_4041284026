"""CLI entry point for the personalized Persian children's story generator."""
import argparse
import asyncio
import json
import logging
from pathlib import Path

from dotenv import load_dotenv

from agents.workflow import generate_story, generate_offline_demo, WorkflowError

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise WorkflowError(f"Input file not found: {path}")
    except json.JSONDecodeError as exc:
        raise WorkflowError(f"Invalid JSON at line {exc.lineno}, column {exc.colno}") from exc


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Personalized Persian children's story generator")
    parser.add_argument("--input", required=True, type=Path, help="Input JSON file")
    parser.add_argument("--output", required=True, type=Path, help="Output JSON file")
    parser.add_argument("--mode", choices=["online", "offline-demo"], default="online")
    parser.add_argument("--log", type=Path, default=BASE_DIR / "logs" / "workflow.log")
    args = parser.parse_args()

    args.log.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=args.log, level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        encoding="utf-8"
    )
    try:
        request = read_json(args.input)
        if args.mode == "offline-demo":
            result = generate_offline_demo(request)
            logging.info("Offline demo completed. This is not a real LLM-agent run.")
        else:
            result = asyncio.run(generate_story(request))
        write_json(args.output, result)
        print(f"Story saved to: {args.output}")
        print(f"Workflow log: {args.log}")
    except (WorkflowError, ValueError, RuntimeError) as exc:
        logging.exception("Workflow failed")
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
