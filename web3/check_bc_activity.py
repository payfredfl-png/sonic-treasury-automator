import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"

TARGETS = [
    {
        "name": "Contract_C",
        "address": Web3.to_checksum_address("0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
        "default_start": 65967877,
    },
    {
        "name": "Contract_B",
        "address": Web3.to_checksum_address("0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
        "default_start": 66415713,
    },
]


def fetch_logs_chunked(w3: Web3, address: str, start_block: int, end_block: int, step: int = 25000):
    logs = []
    cur = start_block
    while cur <= end_block:
        to_blk = min(cur + step - 1, end_block)
        chunk = w3.eth.get_logs(
            {
                "address": address,
                "fromBlock": cur,
                "toBlock": to_blk,
            }
        )
        logs.extend(chunk)
        cur = to_blk + 1
    return logs


def main() -> None:
    parser = argparse.ArgumentParser(description="Check event logs and balance for Contract_B and Contract_C.")
    parser.add_argument("--recent-blocks", type=int, default=200000, help="Look back N blocks from latest (default: 200000)")
    parser.add_argument("--from-creation", action="store_true", help="Scan all the way from each contract's creation block")
    parser.add_argument("--step", type=int, default=25000, help="Block chunk size for eth_getLogs (default: 25000)")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 25}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    latest = w3.eth.block_number
    print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id}, latest: {latest})\n")

    for item in TARGETS:
        name = item["name"]
        addr = item["address"]
        from_blk = item["default_start"] if args.from_creation else max(item["default_start"], latest - args.recent_blocks)
        bal_wei = w3.eth.get_balance(addr)

        print(f"=== {name} ({addr}) ===")
        print(f"  Native S Balance : {w3.from_wei(bal_wei, 'ether')} S ({bal_wei} wei)")
        print(f"  Log Scan Window  : blocks {from_blk} .. {latest} (step={args.step})")

        try:
            logs = fetch_logs_chunked(w3, addr, from_blk, latest, step=args.step)
            print(f"  Total Events Found: {len(logs)}")
            for entry in logs[-10:]:
                topics = [
                    t.hex() if hasattr(t, "hex") else str(t)
                    for t in entry.get("topics", [])
                ]
                tx_h = entry.get("transactionHash")
                tx_hex = tx_h.hex() if hasattr(tx_h, "hex") else str(tx_h)
                data_raw = entry.get("data", b"")
                data_hex = data_raw.hex() if hasattr(data_raw, "hex") else str(data_raw)
                print(
                    f"    block={entry.get('blockNumber')} | tx={tx_hex} | "
                    f"topics={len(topics)} | data=0x{data_hex.removeprefix('0x')[:64]}"
                )
        except Exception as exc:
            print(f"  [!] eth_getLogs error: {exc} (try a smaller --step like 5000)")
        print()


if __name__ == "__main__":
    main()
