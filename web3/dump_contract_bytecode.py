import argparse
from pathlib import Path
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

CONTRACTS = {
    "Contract_B": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
    "Contract_C": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
}


def keccak_hex(data: bytes) -> str:
    h = Web3.keccak(data).hex()
    return h if h.startswith("0x") else "0x" + h


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch full runtime bytecode and code hashes for Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--out-dir", default="", help="Optional directory to save raw hex files")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    out_path = Path(args.out_dir).expanduser() if args.out_dir else None
    if out_path:
        out_path.mkdir(parents=True, exist_ok=True)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")

    for name, raw_addr in CONTRACTS.items():
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        code_hash = keccak_hex(code)
        hex_str = "0x" + code.hex()

        print(f"\n=== {name}: {addr} ===")
        print(f"  Runtime bytes : {len(code)}")
        print(f"  Code hash     : {code_hash}")
        print(f"  Full bytecode : {hex_str}")

        if out_path:
            target_file = out_path / f"{name}_{addr[-4:]}.hex"
            target_file.write_text(hex_str + "\n", encoding="utf-8")
            print(f"  Saved to      : {target_file}")


if __name__ == "__main__":
    main()
