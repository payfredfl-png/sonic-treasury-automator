import argparse
import json
import os
import signal
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

DECIMALS = 18
SCALE = Decimal(10) ** DECIMALS
PERSISTED_KINDS = {"Transfer", "Deposit", "Withdrawal"}

_STOP_REQUESTED = False


def _handle_stop(signum, frame):
    global _STOP_REQUESTED
    _STOP_REQUESTED = True
    print(f"\n[WATCH] Stop signal ({signum}) received; exiting cleanly...")


signal.signal(signal.SIGINT, _handle_stop)
signal.signal(signal.SIGTERM, _handle_stop)


def fmt(wei_val: Decimal, places: int = 6) -> str:
    scaled = wei_val / SCALE
    return f"{scaled:,.{places}f}"


def fmt_plain(wei_val: Decimal, places: int = 6) -> str:
    scaled = wei_val / SCALE
    return f"{scaled:.{places}f}"


def write_json_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def summarize_db(
    db_path: Path,
    top_n: int = 10,
    json_out: Path | None = None,
    quiet: bool = False,
) -> dict | None:
    if not db_path.exists():
        msg = f"[WARN] Database not found: {db_path}"
        if quiet:
            print(msg)
            return None
        raise SystemExit(msg.replace("[WARN]", "[ERR]"))

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        tables = {
            r[0]
            for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            ).fetchall()
        }
        if "wmon_events" not in tables:
            msg = f"[WARN] Table 'wmon_events' not found in {db_path}"
            if quiet:
                print(msg)
                return None
            raise SystemExit(msg.replace("[WARN]", "[ERR]"))

        min_blk, max_blk, total_rows = cur.execute(
            "SELECT MIN(block_number), MAX(block_number), COUNT(*) FROM wmon_events;"
        ).fetchone()

        if not total_rows:
            print(f"[INFO] {db_path} has 0 recorded events.")
            return None

        rows = cur.execute(
            "SELECT block_number, kind, from_addr, to_addr, actor_addr, raw_val FROM wmon_events;"
        ).fetchall()
    finally:
        conn.close()

    kind_counts = defaultdict(int)
    kind_wei = defaultdict(Decimal)

    addr_stats = defaultdict(
        lambda: {
            "event_count": 0,
            "deposit_wei": Decimal(0),
            "withdrawal_wei": Decimal(0),
            "xfer_out_wei": Decimal(0),
            "xfer_in_wei": Decimal(0),
        }
    )

    for _, kind, from_addr, to_addr, actor_addr, raw_val_str in rows:
        if kind not in PERSISTED_KINDS:
            continue
        wei = Decimal(str(raw_val_str))
        kind_counts[kind] += 1
        kind_wei[kind] += wei

        if kind == "Deposit" and actor_addr:
            s = addr_stats[actor_addr.lower()]
            s["event_count"] += 1
            s["deposit_wei"] += wei
        elif kind == "Withdrawal" and actor_addr:
            s = addr_stats[actor_addr.lower()]
            s["event_count"] += 1
            s["withdrawal_wei"] += wei
        elif kind == "Transfer":
            if from_addr:
                s_out = addr_stats[from_addr.lower()]
                s_out["event_count"] += 1
                s_out["xfer_out_wei"] += wei
            if to_addr:
                s_in = addr_stats[to_addr.lower()]
                s_in["event_count"] += 1
                s_in["xfer_in_wei"] += wei

    deposit_wei = kind_wei["Deposit"]
    withdrawal_wei = kind_wei["Withdrawal"]
    net_wrap_wei = deposit_wei - withdrawal_wei
    transfer_wei = kind_wei["Transfer"]
    persisted_total = (
        kind_counts["Transfer"] + kind_counts["Deposit"] + kind_counts["Withdrawal"]
    )

    if not quiet:
        print("==========================================================================")
        print(f"WMON DB SUMMARY -> {db_path}")
        print(f"Blocks          : {min_blk}..{max_blk} ({max_blk - min_blk + 1} block span)")
        print(
            f"Recorded Events : {persisted_total} "
            f"(T={kind_counts['Transfer']}, D={kind_counts['Deposit']}, W={kind_counts['Withdrawal']})"
        )
        print("==========================================================================")
        print("--- Net Wrap / Unwrap Flow ---")
        print(f"Deposits (MON -> WMON) : +{fmt(deposit_wei)} MON   ({kind_counts['Deposit']} events)")
        print(f"Withdrawals (WMON->MON): -{fmt(withdrawal_wei)} WMON  ({kind_counts['Withdrawal']} events)")
        net_sign = "+" if net_wrap_wei >= 0 else ""
        net_label = "NET WRAP INFLOW" if net_wrap_wei >= 0 else "NET UNWRAP OUTFLOW"
        print(f"{net_label:23s}: {net_sign}{fmt(net_wrap_wei)} tokens")
        print(f"Transfer Volume        :  {fmt(transfer_wei)} WMON  ({kind_counts['Transfer']} events)")

    ranked = sorted(
        addr_stats.items(),
        key=lambda kv: (
            kv[1]["deposit_wei"]
            + kv[1]["withdrawal_wei"]
            + kv[1]["xfer_out_wei"]
            + kv[1]["xfer_in_wei"]
        ),
        reverse=True,
    )[:top_n]

    if not quiet:
        print(f"\n--- Top {len(ranked)} Active Addresses by Total Volume ---")
        print(
            f"{'Address':42} | {'Events':>6} | {'Deposit (+MON)':>16} | "
            f"{'Withdraw (-WMON)':>16} | {'Xfer Out':>15} | {'Xfer In':>15}"
        )
        print("-" * 118)

    top_addresses_json = []
    for addr, st in ranked:
        total_vol_wei = (
            st["deposit_wei"] + st["withdrawal_wei"] + st["xfer_out_wei"] + st["xfer_in_wei"]
        )
        if not quiet:
            print(
                f"{addr:42} | {st['event_count']:6d} | "
                f"{fmt(st['deposit_wei'], 2):>16} | {fmt(st['withdrawal_wei'], 2):>16} | "
                f"{fmt(st['xfer_out_wei'], 2):>15} | {fmt(st['xfer_in_wei'], 2):>15}"
            )
        top_addresses_json.append(
            {
                "address": addr,
                "event_count": st["event_count"],
                "deposit_raw": str(st["deposit_wei"]),
                "deposit_mon": fmt_plain(st["deposit_wei"]),
                "withdrawal_raw": str(st["withdrawal_wei"]),
                "withdrawal_wmon": fmt_plain(st["withdrawal_wei"]),
                "transfer_out_raw": str(st["xfer_out_wei"]),
                "transfer_out_wmon": fmt_plain(st["xfer_out_wei"]),
                "transfer_in_raw": str(st["xfer_in_wei"]),
                "transfer_in_wmon": fmt_plain(st["xfer_in_wei"]),
                "total_volume_raw": str(total_vol_wei),
                "total_volume_tokens": fmt_plain(total_vol_wei),
            }
        )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "db_path": str(db_path),
        "block_range": {
            "from_block": min_blk,
            "to_block": max_blk,
            "span_blocks": (max_blk - min_blk + 1),
        },
        "event_counts": {
            "total": persisted_total,
            "transfer": kind_counts["Transfer"],
            "deposit": kind_counts["Deposit"],
            "withdrawal": kind_counts["Withdrawal"],
        },
        "flow": {
            "deposits_mon": fmt_plain(deposit_wei),
            "deposits_raw": str(deposit_wei),
            "withdrawals_wmon": fmt_plain(withdrawal_wei),
            "withdrawals_raw": str(withdrawal_wei),
            "net_wrap_flow_tokens": fmt_plain(net_wrap_wei),
            "net_wrap_flow_raw": str(net_wrap_wei),
            "net_direction": "NET_WRAP_INFLOW" if net_wrap_wei >= 0 else "NET_UNWRAP_OUTFLOW",
            "transfer_volume_wmon": fmt_plain(transfer_wei),
            "transfer_volume_raw": str(transfer_wei),
        },
        "top_addresses": top_addresses_json,
    }

    if json_out is not None:
        write_json_report(json_out, report)
        if not quiet:
            print(f"\n[JSON] Report written -> {json_out}")

    return report


def parse_args() -> argparse.Namespace:
    default_json = os.environ.get("WMON_SUMMARY_JSON", "").strip()
    default_interval = float(os.environ.get("WMON_WATCH_INTERVAL", "0"))
    default_top_n = int(os.environ.get("WMON_TOP_N", "10"))
    default_db = os.environ.get("WMON_DB_PATH", "wmon_events.db")

    parser = argparse.ArgumentParser(description="Summarize wmon_events.db into console and/or JSON.")
    parser.add_argument("--db", default=default_db, help="Path to SQLite DB")
    parser.add_argument("--top", type=int, default=default_top_n, help="Top N addresses")
    parser.add_argument("--json-out", default=default_json, help="Optional JSON report path")
    parser.add_argument(
        "--watch",
        type=float,
        default=default_interval,
        help="Refresh interval in seconds (> 0 enables continuous watch mode)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Compact single-line watch status instead of printing full table every tick",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    db_path = Path(args.db)
    json_out = Path(args.json_out) if args.json_out.strip() else None
    interval = max(0.0, float(args.watch))

    if interval <= 0:
        summarize_db(db_path, args.top, json_out, quiet=False)
        return

    print(
        f"[WATCH] Refreshing {json_out or 'console'} from {db_path} every {interval}s "
        f"(Ctrl+C to stop)..."
    )
    tick = 0
    while not _STOP_REQUESTED:
        tick += 1
        rep = summarize_db(db_path, args.top, json_out, quiet=args.quiet)
        if args.quiet and rep:
            flw = rep["flow"]
            cnt = rep["event_counts"]
            print(
                f"[WATCH #{tick}] blks={rep['block_range']['from_block']}..{rep['block_range']['to_block']} "
                f"events={cnt['total']} net={flw['net_wrap_flow_tokens']} ({flw['net_direction']})"
            )

        if _STOP_REQUESTED:
            break
        slept = 0.0
        while not _STOP_REQUESTED and slept < interval:
            step = min(0.25, interval - slept)
            time.sleep(step)
            slept += step


if __name__ == "__main__":
    main()
