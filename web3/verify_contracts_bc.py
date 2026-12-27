import argparse
import time
from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
DEPLOYER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

CONTRACTS = {
    "Contract_B": Web3.to_checksum_address("0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    "Contract_C": Web3.to_checksum_address("0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
}


def inspect_bytecode(w3: Web3) -> None:
    nonce = w3.eth.get_transaction_count(DEPLOYER)
    print(f"[*] Deployer: {DEPLOYER} (current tx count / nonce: {nonce})\n")

    for name, addr in CONTRACTS.items():
        code = w3.eth.get_code(addr)
        code_bytes = bytes(code)
        size = len(code_bytes)
        code_hash = w3.keccak(code_bytes).hex() if size > 0 else "0x" + ("00" * 32)
        print(f"=== {name}: {addr} ===")
        print(f"  Bytecode size : {size} bytes")
        print(f"  Code hash     : {code_hash}")
        if size == 0:
            print("  [!] Warning: no deployed bytecode found at address.")
        print()


def scan_creation_blocks(w3: Web3, start_blk: int, end_blk: int) -> None:
    if start_blk > end_blk:
        raise SystemExit("[-] --from-block must be <= --to-block")

    targets_lower = {k: v.lower() for k, v in CONTRACTS.items()}
    deployer_lower = DEPLOYER.lower()
    found = {}

    print(f"[*] Scanning blocks {start_blk}..{end_blk} for contract creations by {DEPLOYER}...")
    for blk_num in range(start_blk, end_blk + 1):
        blk = w3.eth.get_block(blk_num, full_transactions=True)
        for tx in blk.get("transactions", []):
            tx_from = (tx.get("from") or "").lower()
            if tx_from != deployer_lower:
                continue
            tx_hash = tx["hash"].hex() if hasattr(tx["hash"], "hex") else str(tx["hash"])
            rcpt = w3.eth.get_transaction_receipt(tx_hash)
            created = (rcpt.get("contractAddress") or "").lower()
            for name, t_addr in targets_lower.items():
                if created == t_addr:
                    found[name] = (blk_num, tx_hash, rcpt.get("contractAddress"))
        if len(found) == len(targets_lower):
            break
        if (blk_num - start_blk) % 25 == 24:
            time.sleep(0.2)

    for name in CONTRACTS:
        if name in found:
            b_num, t_hash, c_addr = found[name]
            print(f"  [+] {name} ({c_addr}) created in block {b_num} by {DEPLOYER} | tx: {t_hash}")
        else:
            print(f"  [-] {name}: creation tx not found in range {start_blk}..{end_blk}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Contract_B and Contract_C bytecode hashes and optional creation block range.")
    parser.add_argument("--from-block", type=int, default=None, help="Optional start block for creation tx scan")
    parser.add_argument("--to-block", type=int, default=None, help="Optional end block for creation tx scan")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id}, latest: {w3.eth.block_number})\n")
    inspect_bytecode(w3)

    if args.from_block is not None and args.to_block is not None:
        scan_creation_blocks(w3, args.from_block, args.to_block)
    elif args.from_block is not None or args.to_block is not None:
        raise SystemExit("[-] Pass both --from-block and --to-block together to scan blocks.")


if __name__ == "__main__":
    main()
