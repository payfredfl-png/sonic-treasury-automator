import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146
TARGET_ADDR = Web3.to_checksum_address("0x6cde670929c47f47f19667d9cada5cb1f0a32980")
WS_ADDR = Web3.to_checksum_address("0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38")
PRIMARY_ADDR = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")
PRIMARY_KNOWN_S = Decimal("14.52058408")
FEEM_TARGET_S = Decimal("25.10")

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
    parser = argparse.ArgumentParser(description="Inspect a Sonic Mainnet address for S, wS, nonce, and code.")
    parser.add_argument("--address", default=TARGET_ADDR, help="Target 0x address to check")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    if not Web3.is_address(args.address):
        raise SystemExit(f"[-] Invalid address: {args.address}")
    addr = Web3.to_checksum_address(args.address)

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit(f"[-] Failed to connect to {args.rpc_url}")

    live_chain = w3.eth.chain_id
    if live_chain != CHAIN_ID:
        raise SystemExit(f"[-] Unexpected Chain ID {live_chain}; expected {CHAIN_ID}")

    ws = w3.eth.contract(address=WS_ADDR, abi=WS_ABI)

    native_wei = w3.eth.get_balance(addr)
    ws_wei = ws.functions.balanceOf(addr).call()
    nonce = w3.eth.get_transaction_count(addr)
    code = bytes(w3.eth.get_code(addr))

    native_s = Decimal(native_wei) / Decimal(10**18)
    ws_s = Decimal(ws_wei) / Decimal(10**18)
    addr_total_s = native_s + ws_s
    combined_with_primary = PRIMARY_KNOWN_S + addr_total_s
    remaining_for_feem = max(Decimal("0"), FEEM_TARGET_S - combined_with_primary)

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {live_chain}, block: {w3.eth.block_number})")
    print(f"=== Address Check: {addr} ===")
    print(f"  Account Type : {'Contract' if len(code) > 0 else 'EOA / Uninitialized'} (code={len(code)} bytes)")
    print(f"  Tx Nonce     : {nonce}")
    print(f"  Native S     : {native_s:.8f} S ({native_wei} wei)")
    print(f"  Wrapped wS   : {ws_s:.8f} wS ({ws_wei} wei)")
    print(f"  Address Total: {addr_total_s:.8f} S (native + wS)")
    print("\n=== FeeM Funding Impact (with 0x2F71...8718 @ ~14.52058408 S) ===")
    print(f"  Combined Total   : {combined_with_primary:.8f} S")
    print(f"  FeeM Target      : {FEEM_TARGET_S:.2f} S (25.0 S deposit + 0.10 S buffer)")
    print(f"  Remaining Needed : {remaining_for_feem:.8f} S")


if __name__ == "__main__":
    main()
