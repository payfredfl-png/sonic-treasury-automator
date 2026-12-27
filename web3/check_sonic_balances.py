import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146
WS_ADDR = Web3.to_checksum_address("0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38")
PRIMARY_DEPLOYER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")
TARGET_S = Decimal("25.10")

WS_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "account", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    }
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check native S and Wrapped Sonic (wS) balances for one or more Sonic Mainnet addresses."
    )
    parser.add_argument(
        "addresses",
        nargs="+",
        help="One or more 0x Sonic addresses to inspect",
    )
    parser.add_argument(
        "--rpc-url",
        default=DEFAULT_RPC,
        help=f"Sonic Mainnet RPC URL (default: {DEFAULT_RPC})",
    )
    parser.add_argument(
        "--include-primary",
        action="store_true",
        help=f"Also include primary deployer ({PRIMARY_DEPLOYER}) in the summary",
    )
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit(f"[-] Failed to connect to {args.rpc_url}")

    live_chain = w3.eth.chain_id
    if live_chain != CHAIN_ID:
        raise SystemExit(f"[-] Unexpected Chain ID {live_chain}; expected {CHAIN_ID}")

    ws = w3.eth.contract(address=WS_ADDR, abi=WS_ABI)

    seen = set()
    ordered_addrs = []
    if args.include_primary:
        ordered_addrs.append(PRIMARY_DEPLOYER)
        seen.add(PRIMARY_DEPLOYER.lower())

    for raw_addr in args.addresses:
        if not Web3.is_address(raw_addr):
            raise SystemExit(f"[-] Invalid EVM address: {raw_addr}")
        csum = Web3.to_checksum_address(raw_addr)
        if csum.lower() not in seen:
            seen.add(csum.lower())
            ordered_addrs.append(csum)

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {live_chain}, latest: {w3.eth.block_number})")
    print(f"[*] wS Contract: {WS_ADDR}\n")

    grand_native = Decimal("0")
    grand_ws = Decimal("0")

    for addr in ordered_addrs:
        native_wei = w3.eth.get_balance(addr)
        ws_wei = ws.functions.balanceOf(addr).call()
        nonce = w3.eth.get_transaction_count(addr)

        native_s = Decimal(native_wei) / Decimal(10**18)
        ws_s = Decimal(ws_wei) / Decimal(10**18)
        combined = native_s + ws_s

        grand_native += native_s
        grand_ws += ws_s

        tag = " [Primary Deployer]" if addr == PRIMARY_DEPLOYER else ""
        print(f"=== {addr}{tag} (nonce={nonce}) ===")
        print(f"  Native S   : {native_s:.8f} S ({native_wei} wei)")
        print(f"  Wrapped wS : {ws_s:.8f} wS ({ws_wei} wei)")
        print(f"  Combined   : {combined:.8f} S\n")

    grand_total = grand_native + grand_ws
    print("=== Summary ===")
    print(f"  Total Native S   : {grand_native:.8f} S")
    print(f"  Total Wrapped wS : {grand_ws:.8f} wS")
    print(f"  Grand Total      : {grand_total:.8f} S")
    if args.include_primary:
        shortfall = max(Decimal("0"), TARGET_S - grand_total)
        print(f"  Target Threshold : {TARGET_S:.2f} S (shortfall: {shortfall:.8f} S)")


if __name__ == "__main__":
    main()
