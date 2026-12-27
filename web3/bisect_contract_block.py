import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"


def has_code_at(w3: Web3, addr: str, block_num: int) -> bool:
    code = w3.eth.get_code(addr, block_identifier=block_num)
    return len(bytes(code)) > 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Binary-search earliest block with non-empty code for a contract.")
    parser.add_argument("--address", required=True, help="Target contract address (0x...)")
    parser.add_argument("--low", type=int, required=True, help="Known block where contract had 0 bytes of code")
    parser.add_argument("--high", type=int, required=True, help="Known block where contract already had code")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    addr = Web3.to_checksum_address(args.address)
    low, high = args.low, args.high

    if low >= high:
        raise SystemExit("[-] --low must be strictly less than --high")
    if has_code_at(w3, addr, low):
        raise SystemExit(f"[-] Contract already has code at --low block {low}; lower --low.")
    if not has_code_at(w3, addr, high):
        raise SystemExit(f"[-] Contract still has 0 bytes at --high block {high}; raise --high.")

    print(f"[*] Bisecting deployment block for {addr} in range ({low}, {high}]...")
    steps = 0
    while low + 1 < high:
        mid = (low + high) // 2
        steps += 1
        present = has_code_at(w3, addr, mid)
        state = "HAS CODE" if present else "EMPTY"
        print(f"    step {steps:2d}: block {mid} -> {state} (window: {low}..{high})")
        if present:
            high = mid
        else:
            low = mid

    print(f"\n[+] Earliest block with code present: {high} (empty at block {low})")
    blk = w3.eth.get_block(high, full_transactions=True)
    for tx in blk.get("transactions", []):
        tx_hash = tx["hash"].hex() if hasattr(tx["hash"], "hex") else str(tx["hash"])
        rcpt = w3.eth.get_transaction_receipt(tx_hash)
        created = (rcpt.get("contractAddress") or "").lower()
        if created == addr.lower():
            print(f"[+] Creation tx in block {high}: {tx_hash}")
            print(f"    From : {Web3.to_checksum_address(tx['from'])}")
            print(f"    Nonce: {tx.get('nonce')}")
            break


if __name__ == "__main__":
    main()
