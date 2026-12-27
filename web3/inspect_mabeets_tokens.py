import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

MABEETS_ADDR = "0x973670ce19594F857A7cD85EE834c7a74a941684"
TOKEN_IDS = [2492, 2504, 2517]

# Common uint256 getter selectors to probe via read-only eth_call
UINT_GETTERS = [
    ("position(uint256)", "0x99fbab88"),
    ("positions(uint256)", "0x99fbab88"),
    ("tokenURI(uint256)", "0xc87b56dd"),
    ("levelOf(uint256)", "0x494b6697"),
    ("pendingReward(uint256)", "0x9289a575"),
]


def pad_uint(val: int) -> str:
    return hex(val).replace("0x", "").rjust(64, "0")


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only probe for maBEETS token getters.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    contract = Web3.to_checksum_address(MABEETS_ADDR)
    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Contract : {contract}\n")

    for tid in TOKEN_IDS:
        print(f"=== tokenId = {tid} ===")
        for label, sel in UINT_GETTERS:
            try:
                raw = bytes(w3.eth.call({"to": contract, "data": sel + pad_uint(tid)}))
                print(f"  {label:<24} -> 0x{raw.hex()}")
            except Exception as exc:
                print(f"  {label:<24} -> <revert/err: {exc.__class__.__name__}>")
        print()


if __name__ == "__main__":
    main()
