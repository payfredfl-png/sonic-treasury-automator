import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

ERC20_META_ABI = [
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

V2_POOL_ABI = [
    {
        "inputs": [],
        "name": "getReserves",
        "outputs": [
            {"name": "reserve0", "type": "uint112"},
            {"name": "reserve1", "type": "uint112"},
            {"name": "blockTimestampLast", "type": "uint32"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "token0",
        "outputs": [{"name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "token1",
        "outputs": [{"name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
]

BALANCER_POOL_ABI = [
    {
        "inputs": [],
        "name": "getTokens",
        "outputs": [{"name": "", "type": "address[]"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "tokens",
        "outputs": [{"name": "", "type": "address[]"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "getBalances",
        "outputs": [{"name": "", "type": "uint256[]"}],
        "stateMutability": "view",
        "type": "function",
    },
]


def token_info(w3: Web3, token_addr: str) -> tuple[str, int, str]:
    csum = Web3.to_checksum_address(token_addr)
    tok = w3.eth.contract(address=csum, abi=ERC20_META_ABI)
    try:
        sym = tok.functions.symbol().call()
    except Exception:
        sym = csum[:8] + "..."
    try:
        dec = int(tok.functions.decimals().call())
    except Exception:
        dec = 18
    return sym, dec, csum


def try_v2_reserves(w3: Web3, pool_addr: str) -> bool:
    pool = w3.eth.contract(address=pool_addr, abi=V2_POOL_ABI)
    try:
        t0 = pool.functions.token0().call()
        t1 = pool.functions.token1().call()
        res = pool.functions.getReserves().call()
    except Exception:
        return False

    r0_raw = int(res[0])
    r1_raw = int(res[1])
    ts_last = int(res[2]) if len(res) > 2 else 0

    sym0, dec0, c0 = token_info(w3, t0)
    sym1, dec1, c1 = token_info(w3, t1)

    amt0 = Decimal(r0_raw) / Decimal(10**dec0)
    amt1 = Decimal(r1_raw) / Decimal(10**dec1)

    print("  Interface         : V2-style (token0 / token1 / getReserves)")
    if ts_last:
        print(f"  BlockTimestampLast: {ts_last}")
    print(f"  Reserve 0 ({sym0} @ {c0}): {amt0:.8f} ({r0_raw} raw, dec={dec0})")
    print(f"  Reserve 1 ({sym1} @ {c1}): {amt1:.8f} ({r1_raw} raw, dec={dec1})")
    if amt0 > 0 and amt1 > 0:
        print(f"  Spot Ratio ({sym0}/{sym1})  : {(amt1 / amt0):.8f}")
        print(f"  Spot Ratio ({sym1}/{sym0})  : {(amt0 / amt1):.8f}")
    return True


def try_balancer_pool(w3: Web3, pool_addr: str) -> bool:
    pool = w3.eth.contract(address=pool_addr, abi=BALANCER_POOL_ABI)
    tokens = None
    for fn_name in ("getTokens", "tokens"):
        try:
            tokens = getattr(pool.functions, fn_name)().call()
            if tokens:
                break
        except Exception:
            continue

    if not tokens:
        return False

    balances = None
    try:
        balances = pool.functions.getBalances().call()
    except Exception:
        balances = None

    print(f"  Interface         : Pool Token List ({len(tokens)} tokens)")
    for idx, t_addr in enumerate(tokens):
        sym, dec, c_addr = token_info(w3, t_addr)
        if balances is not None and idx < len(balances):
            raw_bal = int(balances[idx])
        else:
            erc = w3.eth.contract(address=c_addr, abi=ERC20_META_ABI)
            raw_bal = int(erc.functions.balanceOf(pool_addr).call())
        human_bal = Decimal(raw_bal) / Decimal(10**dec)
        print(f"  Token {idx} ({sym} @ {c_addr}): {human_bal:.8f} ({raw_bal} raw, dec={dec})")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Read token reserves directly on-chain from a Sonic pool contract.")
    parser.add_argument("pool_address", help="0x address of the pool contract on Sonic Mainnet")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    if not Web3.is_address(args.pool_address):
        raise SystemExit(f"[-] Invalid pool address: {args.pool_address}")

    pool_addr = Web3.to_checksum_address(args.pool_address)
    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID}) at {args.rpc_url}")

    code = bytes(w3.eth.get_code(pool_addr))
    if len(code) == 0:
        raise SystemExit(f"[-] No contract bytecode found at {pool_addr}")

    print(f"[*] Connected to Sonic Mainnet (block: {w3.eth.block_number})")
    print(f"=== Pool Reserves: {pool_addr} ({len(code)} bytes) ===")

    if try_v2_reserves(w3, pool_addr):
        return
    if try_balancer_pool(w3, pool_addr):
        return

    print("  [!] Standard V2 getReserves() or pool token list methods did not match this pool ABI.")
    print("      If it's a concentrated liquidity (CL/V3) or custom vault pool, check its verified ABI on SonicScan.")


if __name__ == "__main__":
    main()
