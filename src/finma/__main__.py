"""The finma command. Every command except `serve` prints JSON, for people and agents."""

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

from finma import ledger


def _param(text: str) -> tuple[str, Any]:
    key, sep, value = text.partition("=")
    if not sep:
        raise argparse.ArgumentTypeError(f"{text!r} is not key=value")
    try:
        return key, json.loads(value)
    except json.JSONDecodeError:
        return key, value


def _print(value: Any) -> None:
    print(json.dumps(value, indent=2, default=str))


def main(argv: list[str] | None = None) -> int:
    from finma.importers import IMPORTERS

    env_ledger = os.environ.get("FINMA_LEDGER")
    ledger_arg = argparse.ArgumentParser(add_help=False)
    ledger_arg.add_argument(
        "--ledger",
        type=Path,
        default=Path(env_ledger) if env_ledger else None,
        required=not env_ledger,
        help="the main ledger file (default: $FINMA_LEDGER)",
    )

    cli = argparse.ArgumentParser(prog="finma", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)

    serve = commands.add_parser("serve", parents=[ledger_arg], help="run the API and Fava")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    serve.add_argument("--reload", action="store_true", help="restart on code changes")

    init = commands.add_parser("init", help="write an empty ledger into a new directory")
    init.add_argument("directory", type=Path)

    commands.add_parser("summary", parents=[ledger_arg], help="net worth and month flows")

    imp = commands.add_parser("import", parents=[ledger_arg], help="stage a bank statement")
    imp.add_argument("kind", choices=sorted(IMPORTERS))
    imp.add_argument("file", type=Path)
    imp.add_argument("--write", action="store_true", help="append to the inbox (default: show)")

    get = commands.add_parser("bars", help="save daily bars from Yahoo Finance as CSV")
    get.add_argument("symbol", help="for example DHT, BTC-USD, NESN.SW")
    get.add_argument("file", type=Path)
    get.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2015, 1, 1))

    bt = commands.add_parser("backtest", help="backtest a strategy on a CSV of bars")
    bt.add_argument("strategy", help="a module in finma.strategies, or a dotted module path")
    bt.add_argument("bars", type=Path, help="CSV: time,open,high,low,close,volume")
    bt.add_argument("-p", "--param", type=_param, action="append", default=[], metavar="K=V")
    bt.add_argument("--cost-bps", type=float, default=10.0, help="cost per side (default: 10)")
    bt.add_argument("--flat-overnight", action="store_true", help="close every position daily")

    args = cli.parse_args(argv)
    try:
        match args.command:
            case "serve":
                import uvicorn

                os.environ["FINMA_LEDGER"] = str(args.ledger.resolve())
                uvicorn.run(
                    "finma.api:create_app",
                    factory=True,
                    host=args.host,
                    port=args.port,
                    reload=args.reload,
                )
            case "init":
                _print({"ledger": ledger.init(args.directory)})
            case "summary":
                from finma.api import today

                _print(ledger.summary(args.ledger, today()))
            case "import":
                txs = IMPORTERS[args.kind](args.file.read_text(encoding="utf-8"))
                staged = ledger.stage(args.ledger, txs, write=args.write)
                print(staged.text, end="", file=sys.stderr)
                _print({"added": staged.added, "skipped": staged.skipped, "written": args.write})
            case "bars":
                from finma import trading

                start = dt.datetime.combine(args.start, dt.time(), dt.UTC)
                bars = trading.fetch_bars(args.symbol, start)
                trading.save_bars(args.file, bars)
                last = bars[-1].time.date() if bars else None
                _print({"symbol": args.symbol, "bars": len(bars), "last": last})
            case "backtest":
                from finma import trading

                strategy = trading.load_strategy(args.strategy, dict(args.param))
                bars = trading.load_bars(args.bars)
                result = trading.backtest(
                    strategy, bars, cost_bps=args.cost_bps, flat_overnight=args.flat_overnight
                )
                _print(result.report())
    except (ValueError, OSError) as e:
        print(f"finma: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
