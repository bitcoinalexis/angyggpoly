#!/usr/bin/env python3
import argparse

from polybot.monitor import PolymarketMonitor


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Polymarket BTC Up/Down monitor and trader")
    parser.add_argument("--mode", choices=["live", "discover", "monitor"], default="live")
    parser.add_argument("--interval", type=float, default=0.3)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    monitor = PolymarketMonitor(with_trader=args.mode == "live")
    if args.mode == "live":
        monitor.run_live(args.interval)
    elif args.mode == "discover":
        monitor.run_discovery()
    else:
        monitor.run_overview(max(args.interval, 5))


if __name__ == "__main__":
    main()
