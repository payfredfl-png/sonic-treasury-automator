import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
USDC_ADDR = "0x29219dd400f2Bf60E5a23d13Be72B486D4038894"

ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only check of native S and USDC balance on Sonic Mainnet.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--wallet", default=DEFAULT_WALLET, help="Wallet address to inspect")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    wallet = Web3.to_checksum_address(args.wallet)
    usdc = w3.eth.contract(address=Web3.to_checksum_address(USDC_ADDR), abi=ERC20_ABI)

    s_wei = int(w3.eth.get_balance(wallet))
    s_bal = Decimal(s_wei) / Decimal(10**18)

    symbol = usdc.functions.symbol().call()
    decimals = int(usdc.functions.decimals().call())
    raw_usdc = int(usdc.functions.balanceOf(wallet).call())
    usdc_bal = Decimal(raw_usdc) / Decimal(10**decimals)

    target_s = Decimal("25.10")
    remaining_s = max(Decimal("0"), target_s - s_bal)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Wallet        : {wallet}")
    print(f"[*] Native S      : {s_bal:.8f} S (target 25.10 S | gap ~{remaining_s:.4f} S)")
    print(f"[*] {symbol:<13} : {usdc_bal:.{decimals}f} {symbol} (raw={raw_usdc}, decimals={decimals})")


if __name__ == "__main__":
    main()
