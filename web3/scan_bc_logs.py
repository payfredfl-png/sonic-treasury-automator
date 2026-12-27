import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

TARGETS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def pad_topic_addr(addr: str) -> str:
    return "0x" + addr.lower().removeprefix("0x").rjust(64, "0")


def scan_address_logs(w3: Web3, name: str, addr: str, latest: int, total_blocks: int, step: int) -> None:
    padded = pad_topic_addr(addr)
    start_block = max(0, latest - total_blocks)
    print(f"=== {name}: {addr} | window {start_block}..{latest} (step={step}) ===")

    emitted_logs: list[dict] = []
    indexed_ref_logs: list[dict] = []
    errors: list[str] = []

    cur = start_block
    while cur <= latest:
        end = min(latest, cur + step - 1)

        # 1. Logs emitted directly by Contract_B / Contract_C
        try:
            batch_emitted = w3.eth.get_logs({"fromBlock": cur, "toBlock": end, "address": addr})
            emitted_logs.extend(batch_emitted)
        except Exception as exc:
            errors.append(f"emitted[{cur}..{end}]: {exc}")

        # 2. Other contracts indexing this address in topic1 or topic2 (e.g., Transfer/approval/registry events)
        for topic_pos in (1, 2):
            topics_filter: list[str | None] = [None, None, None]
            topics_filter[topic_pos] = padded
            try:
                batch_ref = w3.eth.get_logs({"fromBlock": cur, "toBlock": end, "topics": topics_filter})
                indexed_ref_logs.extend(batch_ref)
            except Exception as exc:
                errors.append(f"topic{topic_pos}[{cur}..{end}]: {exc}")

        cur = end + 1

    print(f"  Direct logs emitted by contract : {len(emitted_logs)}")
    for lg in emitted_logs[-10:]:
        t0 = "0x" + bytes(lg["topics"][0]).hex().removeprefix("0x") if lg.get("topics") else "none"
        print(f"    blk={lg['blockNumber']} tx={lg['transactionHash'].hex()[:18]}... topic0={t0}")

    print(f"  External logs indexing address   : {len(indexed_ref_logs)}")
    by_emitter: dict[str, int] = {}
    for lg in indexed_ref_logs:
        em = Web3.to_checksum_address(lg["address"])
        by_emitter[em] = by_emitter.get(em, 0) + 1
    for em, cnt in sorted(by_emitter.items(), key=lambda x: -x[1])[:10]:
        print(f"    emitter={em}: {cnt} log(s)")

    if errors:
        print(f"  RPC range/log warnings ({len(errors)}):")
        for err in errors[:5]:
            short = err if len(err) <= 110 else err[:110] + "..."
            print(f"    [!] {short}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan chunked event logs and state clues for Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--blocks", type=int, default=4000, help="Lookback window in blocks (default: 4000)")
    parser.add_argument("--step", type=int, default=1000, help="Block chunk size per eth_getLogs call (default: 1000)")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    latest = w3.eth.block_number
    print(f"[*] Connected to Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {latest})\n")

    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        bal_s = Decimal(w3.eth.get_balance(addr)) / Decimal(10**18)
        nonce = w3.eth.get_transaction_count(addr)
        print(f"[i] {name} ({addr}): code={len(code)}B | bal={bal_s:.8f} S | nonce={nonce}")

    print()
    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        scan_address_logs(w3, name, addr, latest, max(1, args.blocks), max(1, args.step))


if __name__ == "__main__":
    main()
