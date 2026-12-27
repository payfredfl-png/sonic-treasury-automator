import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
TARGET_S = Decimal("25.10")  # 25.0 S registrationFee() + ~0.10 S gas buffer

TOKENS = [
    ("wS", "0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38"),
    ("stS", "0xe5da20f15420ad15de0fa650600afc998bbe3955"),
    ("BEETS", "0x2D0E0814E62D80056181F5cd932274405966e4f0"),
]


def pad_addr(addr: str) -> str:
    return addr.lower().replace("0x", "").rjust(64, "0")


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only balance check for S, wS, stS, and BEETS on Sonic Mainnet.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--wallet", default=DEFAULT_WALLET, help="Wallet address to inspect")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    wallet = Web3.to_checksum_address(args.wallet)
    s_wei = w3.eth.get_balance(wallet)
    s_bal = Decimal(s_wei) / Decimal(10**18)
    gap_s = TARGET_S - s_bal

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Wallet : {wallet}\n")
    print(f"  {'S (native)':<14} -> {s_bal:.8f} S  (wei: {s_wei})")

    for symbol, raw_addr in TOKENS:
        token_addr = Web3.to_checksum_address(raw_addr)
        try:
            raw = bytes(w3.eth.call({"to": token_addr, "data": "0x70a08231" + pad_addr(wallet)}))
            val_wei = int.from_bytes(raw[:32].rjust(32, b"\x00"), "big") if raw else 0
            val_fmt = Decimal(val_wei) / Decimal(10**18)
            print(f"  {symbol:<14} -> {val_fmt:.8f} {symbol}  (wei: {val_wei})")
        except Exception as exc:
            print(f"  {symbol:<14} -> <err: {exc.__class__.__name__}: {exc}>")

    print("\n=== FeeM 25.10 S Funding Check (25.0 S Fee + 0.10 S Gas Buffer) ===")
    if gap_s > 0:
        print(f"  Remaining native S needed : {gap_s:.8f} S")
    else:
        print(f"  Target covered with surplus : {abs(gap_s):.8f} S above {TARGET_S:.2f} S")


if __name__ == "__main__":
    main()
