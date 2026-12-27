import json
import os
import signal
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TARGET_ADDRESS = "0x3bd359C1119dA7Da1D913D1C4D2B7c461115433A"
WMON_DECIMALS = 18

LOG_SINK = os.environ.get("WMON_LOG_SINK", "both").strip().lower()
JSONL_PATH = Path(os.environ.get("WMON_JSONL_PATH", "wmon_events.jsonl"))
DB_PATH = Path(os.environ.get("WMON_DB_PATH", "wmon_events.db"))
WATERMARK_PATH = Path(os.environ.get("WMON_WATERMARK_PATH", "wmon_watermark.json"))

POLL_INTERVAL_SEC = float(os.environ.get("WMON_POLL_INTERVAL", "4.0"))
INITIAL_WINDOW_BLOCKS = int(os.environ.get("WMON_INITIAL_WINDOW", "50"))
MAX_CATCHUP_BLOCKS = int(os.environ.get("WMON_MAX_CATCHUP_BLOCKS", "200"))
INITIAL_LOG_STEP = int(os.environ.get("WMON_LOG_STEP", "50"))
MAX_ITERATIONS = int(os.environ.get("WMON_MAX_ITERATIONS", "0"))
PRINT_METADATA_EVERY = int(os.environ.get("WMON_METADATA_EVERY", "15"))

RPC_ENDPOINTS = [
    u.strip()
    for u in os.environ.get(
        "MONAD_RPC_URLS",
        "https://rpc.monad.xyz,https://rpc1.monad.xyz,https://rpc-mainnet.monadinfra.com",
    ).split(",")
    if u.strip()
]

SELECTORS = {
    "name": "0x06fdde03",
    "symbol": "0x95d89b41",
    "decimals": "0x313ce567",
    "totalSupply": "0x18160ddd",
}

TOPIC_TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
TOPIC_APPROVAL = "0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925"
TOPIC_DEPOSIT = "0xe1fffcc4923d04b559f4d29a8bfc6cda04eb5b0d3c460751c2402c5c5cc9109c"
TOPIC_WITHDRAWAL = "0x7fcf532c15f0a6db0bd6d0e038bea71d30d808c7d98cb3bf7268a95bf5081b65"

PERSISTED_KINDS = {"Transfer", "Deposit", "Withdrawal"}

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "MonadRpcProbe/1.4 (Termux)",
}

_STOP_REQUESTED = False


def _handle_stop(signum, frame):
    global _STOP_REQUESTED
    _STOP_REQUESTED = True
    print(f"\n[STREAM] Stop signal ({signum}) received; finishing current tick...")


signal.signal(signal.SIGINT, _handle_stop)
signal.signal(signal.SIGTERM, _handle_stop)


def rpc_call(rpc_url: str, method: str, params: list, req_id: int = 1):
    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": req_id,
    }).encode("utf-8")

    req = urllib.request.Request(rpc_url, data=payload, headers=HEADERS, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if "error" in body:
            return None, f"RPC error ({body['error'].get('code')}): {body['error'].get('message')}"
        return body.get("result"), None
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")[:200]
        return None, f"HTTP {err.code} {err.reason}: {detail}"
    except Exception as exc:
        return None, f"Transport error: {exc}"


def pick_healthy_rpc() -> tuple[str, int, int] | None:
    for idx, url in enumerate(RPC_ENDPOINTS, start=1):
        chain_hex, err1 = rpc_call(url, "eth_chainId", [], idx * 10 + 1)
        block_hex, err2 = rpc_call(url, "eth_blockNumber", [], idx * 10 + 2)
        if not err1 and not err2 and chain_hex and block_hex:
            return url, int(chain_hex, 16), int(block_hex, 16)
        print(f"[WARN] RPC {url} skipped -> {err1 or err2}")
    return None


def load_watermark(path: Path) -> int | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        val = data.get("last_seen_block")
        if val is not None:
            return int(val)
    except Exception as exc:
        print(f"[WARN] Could not read watermark {path}: {exc}")
    return None


def save_watermark(path: Path, last_seen_block: int, chain_id: int, rpc_url: str) -> None:
    payload = {
        "contract_address": TARGET_ADDRESS.lower(),
        "chain_id": chain_id,
        "last_seen_block": int(last_seen_block),
        "rpc_url": rpc_url,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def decode_abi_string(hex_data: str | None) -> str | None:
    if not hex_data or hex_data == "0x":
        return None
    raw = bytes.fromhex(hex_data[2:])
    if len(raw) >= 96:
        offset = int.from_bytes(raw[0:32], "big")
        if offset + 32 <= len(raw):
            length = int.from_bytes(raw[offset : offset + 32], "big")
            data = raw[offset + 32 : offset + 32 + length]
            return data.decode("utf-8", errors="replace").strip("\x00")
    return raw.rstrip(b"\x00").decode("utf-8", errors="replace").strip() or None


def format_units(raw_amount: int, decimals: int = WMON_DECIMALS, precision: int = 6) -> str:
    scaled = raw_amount / (10 ** decimals)
    return f"{scaled:,.{precision}f}"


def parse_topic_address(topic_hex: str | None) -> str | None:
    if not topic_hex or len(topic_hex) < 42:
        return None
    return f"0x{topic_hex[-40:].lower()}"


def decode_log_event(entry: dict, chain_id: int, decimals: int, probe_ts: str) -> dict:
    topics = [t.lower() for t in (entry.get("topics") or [])]
    topic0 = topics[0] if topics else ""
    data_hex = entry.get("data", "0x0")
    data_int = int(data_hex, 16) if data_hex and data_hex != "0x" else 0
    blk = int(entry.get("blockNumber", "0x0"), 16)
    tx_hash = (entry.get("transactionHash") or "N/A").lower()
    log_idx_raw = entry.get("logIndex")
    log_idx = (
        int(log_idx_raw, 16)
        if isinstance(log_idx_raw, str) and log_idx_raw.startswith("0x")
        else int(log_idx_raw or 0)
    )

    base = {
        "recorded_at": probe_ts,
        "chain_id": chain_id,
        "contract_address": TARGET_ADDRESS.lower(),
        "block_number": blk,
        "tx_hash": tx_hash,
        "log_index": log_idx,
        "raw_val": str(data_int),
    }

    if topic0 == TOPIC_TRANSFER:
        src = parse_topic_address(topics[1] if len(topics) > 1 else None)
        dst = parse_topic_address(topics[2] if len(topics) > 2 else None)
        return {
            **base,
            "kind": "Transfer",
            "from_addr": src,
            "to_addr": dst,
            "actor_addr": None,
            "route": f"{src or 'N/A'} -> {dst or 'N/A'}",
            "formatted_amt": f"{format_units(data_int, decimals)} WMON",
            "display_amt": f"{format_units(data_int, decimals)} WMON",
        }

    if topic0 == TOPIC_APPROVAL:
        owner = parse_topic_address(topics[1] if len(topics) > 1 else None)
        spender = parse_topic_address(topics[2] if len(topics) > 2 else None)
        return {
            **base,
            "kind": "Approval",
            "from_addr": owner,
            "to_addr": spender,
            "actor_addr": None,
            "route": f"owner={owner or 'N/A'} -> spender={spender or 'N/A'}",
            "formatted_amt": f"{format_units(data_int, decimals)} WMON",
            "display_amt": f"{format_units(data_int, decimals)} WMON",
        }

    if topic0 == TOPIC_DEPOSIT:
        dst = parse_topic_address(topics[1] if len(topics) > 1 else None)
        wad = data_int if data_int else (int(topics[2], 16) if len(topics) > 2 else 0)
        return {
            **base,
            "raw_val": str(wad),
            "kind": "Deposit",
            "from_addr": None,
            "to_addr": dst,
            "actor_addr": dst,
            "route": f"dst={dst or 'N/A'}",
            "formatted_amt": f"{format_units(wad, decimals)} MON",
            "display_amt": f"+{format_units(wad, decimals)} MON -> WMON",
        }

    if topic0 == TOPIC_WITHDRAWAL:
        src = parse_topic_address(topics[1] if len(topics) > 1 else None)
        wad = data_int if data_int else (int(topics[2], 16) if len(topics) > 2 else 0)
        return {
            **base,
            "raw_val": str(wad),
            "kind": "Withdrawal",
            "from_addr": src,
            "to_addr": None,
            "actor_addr": src,
            "route": f"src={src or 'N/A'}",
            "formatted_amt": f"{format_units(wad, decimals)} WMON",
            "display_amt": f"-{format_units(wad, decimals)} WMON -> MON",
        }

    return {
        **base,
        "kind": f"Log({topic0[:10] or 'unknown'})",
        "from_addr": None,
        "to_addr": None,
        "actor_addr": None,
        "route": "N/A",
        "formatted_amt": f"{format_units(data_int, decimals)} WMON",
        "display_amt": f"{format_units(data_int, decimals)} WMON",
    }


def append_jsonl(events: list[dict], path: Path) -> int:
    existing_keys = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                existing_keys.add(f"{rec.get('tx_hash')}:{rec.get('log_index')}")
            except json.JSONDecodeError:
                continue

    appended = 0
    with path.open("a", encoding="utf-8") as fh:
        for ev in events:
            key = f"{ev['tx_hash']}:{ev['log_index']}"
            if key in existing_keys:
                continue
            record = {
                "recorded_at": ev["recorded_at"],
                "chain_id": ev["chain_id"],
                "contract_address": ev["contract_address"],
                "block_number": ev["block_number"],
                "tx_hash": ev["tx_hash"],
                "log_index": ev["log_index"],
                "kind": ev["kind"],
                "from_addr": ev["from_addr"],
                "to_addr": ev["to_addr"],
                "actor_addr": ev["actor_addr"],
                "raw_val": ev["raw_val"],
                "formatted_amt": ev["formatted_amt"],
            }
            fh.write(json.dumps(record) + "\n")
            existing_keys.add(key)
            appended += 1
    return appended


def append_sqlite(events: list[dict], db_path: Path) -> int:
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS wmon_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recorded_at TEXT NOT NULL,
                chain_id INTEGER NOT NULL,
                contract_address TEXT NOT NULL,
                block_number INTEGER NOT NULL,
                tx_hash TEXT NOT NULL,
                log_index INTEGER NOT NULL,
                kind TEXT NOT NULL,
                from_addr TEXT,
                to_addr TEXT,
                actor_addr TEXT,
                raw_val TEXT NOT NULL,
                formatted_amt TEXT NOT NULL,
                UNIQUE(tx_hash, log_index)
            )
        """)
        before_changes = conn.total_changes
        for ev in events:
            cur.execute(
                """
                INSERT OR IGNORE INTO wmon_events (
                    recorded_at, chain_id, contract_address, block_number,
                    tx_hash, log_index, kind, from_addr, to_addr, actor_addr,
                    raw_val, formatted_amt
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev["recorded_at"],
                    ev["chain_id"],
                    ev["contract_address"],
                    ev["block_number"],
                    ev["tx_hash"],
                    ev["log_index"],
                    ev["kind"],
                    ev["from_addr"],
                    ev["to_addr"],
                    ev["actor_addr"],
                    ev["raw_val"],
                    ev["formatted_amt"],
                ),
            )
        conn.commit()
        return conn.total_changes - before_changes
    finally:
        conn.close()


def persist_events(events: list[dict], sink: str) -> tuple[int, int]:
    filtered = [e for e in events if e["kind"] in PERSISTED_KINDS]
    if sink == "none" or not filtered:
        return 0, 0

    added_jsonl = 0
    added_db = 0
    if sink in ("jsonl", "both"):
        added_jsonl = append_jsonl(filtered, JSONL_PATH)
    if sink in ("sqlite", "both"):
        added_db = append_sqlite(filtered, DB_PATH)
    return added_jsonl, added_db


def eth_call_contract(rpc_url: str, to_addr: str, data_hex: str, req_id: int) -> str | None:
    res, err = rpc_call(rpc_url, "eth_call", [{"to": to_addr, "data": data_hex}, "latest"], req_id)
    if err:
        return None
    return res


def fetch_token_snapshot(rpc_url: str, address: str) -> dict:
    bal_hex, _ = rpc_call(rpc_url, "eth_getBalance", [address, "latest"], 21)
    name_raw = eth_call_contract(rpc_url, address, SELECTORS["name"], 30)
    sym_raw = eth_call_contract(rpc_url, address, SELECTORS["symbol"], 31)
    dec_raw = eth_call_contract(rpc_url, address, SELECTORS["decimals"], 32)
    sup_raw = eth_call_contract(rpc_url, address, SELECTORS["totalSupply"], 33)

    bal_wei = int(bal_hex, 16) if bal_hex else 0
    decimals = int(dec_raw, 16) if dec_raw and dec_raw != "0x" else WMON_DECIMALS
    supply_wei = int(sup_raw, 16) if sup_raw and sup_raw != "0x" else 0

    return {
        "name": decode_abi_string(name_raw) or "Wrapped MON",
        "symbol": decode_abi_string(sym_raw) or "WMON",
        "decimals": decimals,
        "bal_wei": bal_wei,
        "supply_wei": supply_wei,
    }


def get_logs_adaptive(
    rpc_url: str,
    address: str,
    from_block: int,
    to_block: int,
    topics: list,
    initial_step: int = 50,
    base_req_id: int = 100,
) -> tuple[list, list[str], int]:
    """Fetch eth_getLogs backward in adaptive chunks, shrinking on -32602 range errors."""
    all_logs = []
    warnings = []
    step = max(1, initial_step)
    cursor_to = to_block
    req_counter = base_req_id
    chunks_fetched = 0

    while cursor_to >= from_block:
        cursor_from = max(from_block, cursor_to - step + 1)
        log_filter = {
            "address": address,
            "fromBlock": hex(cursor_from),
            "toBlock": hex(cursor_to),
            "topics": topics,
        }
        req_counter += 1
        res, err = rpc_call(rpc_url, "eth_getLogs", [log_filter], req_counter)

        if not err:
            if isinstance(res, list):
                all_logs.extend(res)
            chunks_fetched += 1
            cursor_to = cursor_from - 1
            continue

        err_low = err.lower()
        range_too_big = (
            "-32602" in err_low
            or "range" in err_low
            or "too large" in err_low
            or "exceed" in err_low
        )
        if range_too_big and step > 1:
            step = max(1, step // 2)
            continue

        warnings.append(f"blocks {cursor_from}..{cursor_to} (step={step}): {err}")
        cursor_to = cursor_from - 1

    all_logs.reverse()
    return all_logs, warnings, chunks_fetched


def poll_once(
    address: str,
    watermark: int | None,
    tick: int,
    decimals_cache: int = WMON_DECIMALS,
) -> tuple[int | None, int]:
    probe_ts = datetime.now(timezone.utc).isoformat()
    healthy = pick_healthy_rpc()
    if not healthy:
        print(f"[TICK {tick}] [WARN] No healthy Monad RPC endpoint responded; retrying next interval.")
        return watermark, decimals_cache

    rpc_url, chain_id, latest_block = healthy

    if watermark is None:
        from_block = max(0, latest_block - max(1, INITIAL_WINDOW_BLOCKS) + 1)
        to_block = latest_block
    else:
        if latest_block <= watermark:
            print(f"[TICK {tick}] No new blocks above watermark={watermark} (head={latest_block}).")
            return watermark, decimals_cache
        from_block = watermark + 1
        to_block = min(latest_block, from_block + max(1, MAX_CATCHUP_BLOCKS) - 1)

    if tick == 1 or (PRINT_METADATA_EVERY > 0 and tick % PRINT_METADATA_EVERY == 0):
        snap = fetch_token_snapshot(rpc_url, address)
        decimals_cache = snap["decimals"]
        print(
            f"[META] {snap['name']} ({snap['symbol']}) | Chain={chain_id} | "
            f"MON={format_units(snap['bal_wei'], decimals_cache)} | "
            f"Supply={format_units(snap['supply_wei'], decimals_cache)}"
        )

    logs, log_warnings, chunks_fetched = get_logs_adaptive(
        rpc_url=rpc_url,
        address=address,
        from_block=from_block,
        to_block=to_block,
        topics=[[TOPIC_TRANSFER, TOPIC_APPROVAL, TOPIC_DEPOSIT, TOPIC_WITHDRAWAL]],
        initial_step=INITIAL_LOG_STEP,
    )

    for w in log_warnings:
        print(f"[TICK {tick}] [WARN] {w}")

    decoded = [decode_log_event(entry, chain_id, decimals_cache, probe_ts) for entry in logs]
    counts = {"Transfer": 0, "Approval": 0, "Deposit": 0, "Withdrawal": 0, "Other": 0}
    deposit_wei = 0
    withdrawal_wei = 0

    for item in decoded:
        kind = item["kind"]
        if kind in counts:
            counts[kind] += 1
        else:
            counts["Other"] += 1
        if kind == "Deposit":
            deposit_wei += int(item["raw_val"])
        elif kind == "Withdrawal":
            withdrawal_wei += int(item["raw_val"])

    print(
        f"[TICK {tick}] blocks {from_block}..{to_block} (head={latest_block}, chunks={chunks_fetched}) | "
        f"logs={len(decoded)} [T={counts['Transfer']} D={counts['Deposit']} W={counts['Withdrawal']} A={counts['Approval']}] | "
        f"+MON={format_units(deposit_wei, decimals_cache)} -WMON={format_units(withdrawal_wei, decimals_cache)}"
    )

    for item in decoded:
        if item["kind"] in PERSISTED_KINDS:
            print(
                f"   -> [{item['kind']}] blk={item['block_number']} idx={item['log_index']} | "
                f"{item['route']} | amt={item['display_amt']} | tx={item['tx_hash'][:18]}..."
            )

    added_jsonl, added_db = persist_events(decoded, LOG_SINK)
    if LOG_SINK != "none":
        print(f"[TICK {tick}] Persisted new -> jsonl=+{added_jsonl}, sqlite=+{added_db} (sink={LOG_SINK})")

    save_watermark(WATERMARK_PATH, to_block, chain_id, rpc_url)
    return to_block, decimals_cache


def stream_events(address: str) -> None:
    watermark = load_watermark(WATERMARK_PATH)
    decimals_cache = WMON_DECIMALS

    print("============================================================")
    print("WMON CONTINUOUS EVENT STREAMER")
    print(f"Contract   : {address}")
    print(f"Watermark  : {WATERMARK_PATH} (initial={watermark if watermark is not None else 'NONE'})")
    print(f"Poll/Catch : interval={POLL_INTERVAL_SEC}s | catchup_cap={MAX_CATCHUP_BLOCKS} blocks")
    print("============================================================")

    tick = 0
    while not _STOP_REQUESTED:
        if MAX_ITERATIONS > 0 and tick >= MAX_ITERATIONS:
            break
        tick += 1
        watermark, decimals_cache = poll_once(address, watermark, tick, decimals_cache)

        if _STOP_REQUESTED or (MAX_ITERATIONS > 0 and tick >= MAX_ITERATIONS):
            break

        slept = 0.0
        while not _STOP_REQUESTED and slept < POLL_INTERVAL_SEC:
            step = min(0.25, POLL_INTERVAL_SEC - slept)
            time.sleep(step)
            slept += step

    print(f"[STREAM] Exited cleanly at watermark={watermark}.")


if __name__ == "__main__":
    stream_events(TARGET_ADDRESS)
