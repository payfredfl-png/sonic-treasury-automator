import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146
TARGET_ADDR = Web3.to_checksum_address("0x973670ce19594F857A7cD85EE834c7a74a941684")
PRIMARY_WALLET = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")
TRANSFER_TOPIC0 = "0x" + Web3.keccak(text="Transfer(address,address,uint256)").hex().removeprefix("0x")

DEFAULT_TOKENS = [
    ("wS", "0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38"),
    ("stS", "0xE5DA20F15420aD15DE0fa650600aFc998bbE3955"),
    ("BEETS", "0x2D0E0814E62D80056181F5cd932274405966e4f0"),
    ("bpt-fbeets-sts", "0x10ac2F9DaE6539E77e372aDB14B1BF8fBD16b3e8"),
    ("USDC", "0x29219dd400f2Bf60E5a23d13Be72B486D4038894"),
    ("scUSD", "0xd3DCe716f3eF535C5Ff8d041c1A41C3bd89b97aE"),
    ("WETH", "0x50c42dEAcD8Fc9773493ED674b675bE577f2634b"),
]

ERC20_ABI = [
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [{"name": "account", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]


def topic_address(addr: str) -> str:
    return "0x" + ("0" * 24) + addr.lower().removeprefix("0x")


def inspect_token(w3: Web3, holder: str, token_addr: str, fallback_sym: str = "") -> None:
    csum = Web3.to_checksum_address(token_addr)
    if len(bytes(w3.eth.get_code(csum))) == 0:
        print(f"  {fallback_sym or csum[:10]} ({csum}): no code")
        return

    tok = w3.eth.contract(address=csum, abi=ERC20_ABI)
    try:
        sym = tok.functions.symbol().call()
    except Exception:
        sym = fallback_sym or (csum[:8] + "...")
    try:
        dec = int(tok.functions.decimals().call())
    except Exception:
        dec = 18

    raw = int(tok.functions.balanceOf(holder).call())
    amt = Decimal(raw) / Decimal(10**dec)
    tag = " <-- NON-ZERO" if raw > 0 else ""
    print(f"  {sym:<14} ({csum}): {amt:.8f} (dec={dec}, raw={raw}){tag}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Check native S, ERC-20 balances, and recent Transfer logs.")
    parser.add_argument("--address", default=TARGET_ADDR, help=f"Target address (default: {TARGET_ADDR})")
    parser.add_argument("--wallet", default=PRIMARY_WALLET, help=f"Wallet to check balanceOf on target contract if ERC20")
    parser.add_argument("--token", action="append", default=[], help="Additional ERC-20 token contract address to check")
    parser.add_argument("--log-window", type=int, default=2000, help="Recent blocks to scan for ERC-20 Transfers (default: 2000)")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    holder = Web3.to_checksum_address(args.address)
    wallet = Web3.to_checksum_address(args.wallet)

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID}) at {args.rpc_url}")

    latest = w3.eth.block_number
    native_wei = w3.eth.get_balance(holder)
    native_s = Decimal(native_wei) / Decimal(10**18)
    nonce = w3.eth.get_transaction_count(holder)
    code_len = len(bytes(w3.eth.get_code(holder)))

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {latest})")
    print(f"=== Target: {holder} ===")
    print(f"  Type     : {'Contract' if code_len > 0 else 'EOA / Uninitialized'} ({code_len} bytes) | nonce={nonce}")
    print(f"  Native S : {native_s:.8f} S ({native_wei} wei)\n")

    if code_len > 0:
        print(f"=== Wallet BalanceOf Target ({wallet}) ===")
        inspect_token(w3, wallet, holder, "TARGET")
        print()

    print("=== ERC-20 Token Balances on Target ===")
    seen = set()
    for sym, t_addr in DEFAULT_TOKENS:
        seen.add(t_addr.lower())
        inspect_token(w3, holder, t_addr, sym)

    for extra_t in args.token:
        if not Web3.is_address(extra_t):
            print(f"  [!] Skipping invalid token address: {extra_t}")
            continue
        csum = Web3.to_checksum_address(extra_t)
        if csum.lower() not in seen:
            seen.add(csum.lower())
            inspect_token(w3, holder, csum)

    from_blk = max(0, latest - max(0, args.log_window))
    padded_holder = topic_address(holder)
    print(f"\n=== Recent ERC-20 Transfer Events ({from_blk}..{latest}) ===")
    try:
        logs_in = w3.eth.get_logs(
            {
                "fromBlock": from_blk,
                "toBlock": latest,
                "topics": [TRANSFER_TOPIC0, None, padded_holder],
            }
        )
        logs_out = w3.eth.get_logs(
            {
                "fromBlock": from_blk,
                "toBlock": latest,
                "topics": [TRANSFER_TOPIC0, padded_holder, None],
            }
        )
        print(f"  Incoming transfers : {len(logs_in)}")
        print(f"  Outgoing transfers : {len(logs_out)}")
        emitted_contracts = sorted({Web3.to_checksum_address(lg["address"]) for lg in (logs_in + logs_out)})
        for c_addr in emitted_contracts:
            inspect_token(w3, holder, c_addr, "LOG_TOKEN")
    except Exception as exc:
        print(f"  [!] Transfer log scan error: {exc}")


if __name__ == "__main__":
    main()
