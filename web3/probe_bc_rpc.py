import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"

TARGETS = {
    "Contract_C": Web3.to_checksum_address("0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
    "Contract_B": Web3.to_checksum_address("0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Check balances, code, and recent eth_getLogs on a Sonic RPC.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--window", type=int, default=500, help="Number of recent blocks to query in one eth_getLogs call (default: 500)")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit(f"[-] Failed to connect to {args.rpc_url}")

    latest = w3.eth.block_number
    from_blk = max(0, latest - max(0, args.window))
    print(f"[*] RPC: {args.rpc_url} | Chain ID: {w3.eth.chain_id} | latest: {latest}\n")

    for name, addr in TARGETS.items():
        bal_wei = w3.eth.get_balance(addr)
        code_len = len(bytes(w3.eth.get_code(addr)))
        print(f"=== {name} ({addr}) ===")
        print(f"  Native S : {w3.from_wei(bal_wei, 'ether')} S | Code bytes: {code_len}")

        try:
            logs = w3.eth.get_logs(
                {
                    "address": addr,
                    "fromBlock": from_blk,
                    "toBlock": latest,
                }
            )
            print(f"  Logs ({from_blk}..{latest}): OK -> {len(logs)} event(s)")
            for item in logs[-5:]:
                tx_h = item.get("transactionHash")
                tx_hex = tx_h.hex() if hasattr(tx_h, "hex") else str(tx_h)
                print(f"    block={item.get('blockNumber')} | tx={tx_hex} | topics={len(item.get('topics', []))}")
        except Exception as exc:
            print(f"  Logs ({from_blk}..{latest}): ERR -> {exc}")
        print()


if __name__ == "__main__":
    main()
