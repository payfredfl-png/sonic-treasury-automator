import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
MABEETS_ADDR = "0x973670ce19594F857A7cD85EE834c7a74a941684"

CALLS_0ARG = [
    ("name()", "0x06fdde03"),
    ("symbol()", "0x95d89b41"),
    ("decimals()", "0x313ce567"),
    ("totalSupply()", "0x18160ddd"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only inspection of maBEETS on Sonic Mainnet.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--wallet", default=DEFAULT_WALLET, help="Wallet address to check balanceOf")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    mabeets = Web3.to_checksum_address(MABEETS_ADDR)
    wallet = Web3.to_checksum_address(args.wallet)
    code_len = len(bytes(w3.eth.get_code(mabeets)))

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] maBEETS : {mabeets} (code_bytes={code_len})")
    print(f"[*] Wallet  : {wallet}\n")

    for label, sel in CALLS_0ARG:
        try:
            raw = bytes(w3.eth.call({"to": mabeets, "data": sel}))
            if label in ("decimals()", "totalSupply()") and len(raw) >= 32:
                val = int.from_bytes(raw[:32], "big")
                print(f"  {label:<16} -> {val} ({Decimal(val)/Decimal(10**18):.6f})")
            else:
                print(f"  {label:<16} -> 0x{raw.hex()}")
        except Exception as exc:
            print(f"  {label:<16} -> <err: {exc.__class__.__name__}>")

    padded_wallet = wallet.lower().replace("0x", "").rjust(64, "0")
    try:
        bal_raw = bytes(w3.eth.call({"to": mabeets, "data": "0x70a08231" + padded_wallet}))
        bal_wei = int.from_bytes(bal_raw[:32].rjust(32, b"\x00"), "big") if bal_raw else 0
        print(f"  {'balanceOf':<16} -> {bal_wei} ({Decimal(bal_wei)/Decimal(10**18):.8f} tokens)")
    except Exception as exc:
        print(f"  {'balanceOf':<16} -> <err: {exc.__class__.__name__}>")


if __name__ == "__main__":
    main()
