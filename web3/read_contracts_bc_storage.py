import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

CONTRACTS = {
    "Contract_B": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
    "Contract_C": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
}


def format_slot(raw_word: bytes) -> str:
    word32 = raw_word.rjust(32, b"\x00")[-32:]
    hex_val = "0x" + word32.hex()
    uint_val = int.from_bytes(word32, "big")
    if uint_val == 0:
        return f"{hex_val} | uint256=0 (zero)"
    addr_candidate = Web3.to_checksum_address("0x" + word32[-20:].hex())
    has_upper_prefix = any(b != 0 for b in word32[:12])
    addr_hint = "" if has_upper_prefix else f" | addr?={addr_candidate}"
    return f"{hex_val} | uint256={uint_val}{addr_hint}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Read initial storage slots (0..5) for Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--max-slot", type=int, default=5, help="Highest storage slot index to read (default: 5)")
    args = parser.parse_args()

    if args.max_slot < 0:
        raise SystemExit("[-] --max-slot must be >= 0")

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")

    for name, raw_addr in CONTRACTS.items():
        addr = Web3.to_checksum_address(raw_addr)
        print(f"\n=== {name}: {addr} (slots 0..{args.max_slot}) ===")
        for slot in range(args.max_slot + 1):
            raw = bytes(w3.eth.get_storage_at(addr, slot))
            print(f"  slot[{slot}]: {format_slot(raw)}")


if __name__ == "__main__":
    main()
