import argparse
import json
import urllib.request
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146
WALLET = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")
SFC_ADDRESS = Web3.to_checksum_address("0xFC00FACE00000000000000000000000000000000")
BEETS_ADDR = Web3.to_checksum_address("0x2D0E0814E62D80056181F5cd932274405966e4f0")
WS_ADDR = Web3.to_checksum_address("0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38")
TARGET_S = Decimal("25.10")

# Common Beets ecosystem contracts on Sonic Mainnet (fBEETS / maBEETS / stS)
KNOWN_BEETS_CONTRACTS = [
    ("fBEETS (Fresh Beets)", "0x10ac2f9dae6539e77e372adb14b1bf8fbd16b3e8"),
    ("stS (Beets Staked S)", "0xE5DA20F15420aD15DE0fa650600aFc998bbE3955"),
]

ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "account", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "totalSupply",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]

SFC_ABI = [
    {
        "inputs": [{"name": "delegator", "type": "address"}, {"name": "toValidatorID", "type": "uint256"}],
        "name": "getStake",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "delegator", "type": "address"}, {"name": "toValidatorID", "type": "uint256"}],
        "name": "pendingRewards",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]


def fetch_odos_quote(token_in: str, amount_in_wei: int, token_out: str, user_addr: str) -> Decimal | None:
    """Query Odos v2 public quote API on Sonic (chainId 146) for an exact read-only swap estimate."""
    url = "https://api.odos.xyz/sor/quote/v2"
    payload = {
        "chainId": CHAIN_ID,
        "inputTokens": [{"tokenAddress": token_in, "amount": str(amount_in_wei)}],
        "outputTokens": [{"tokenAddress": token_out, "proportion": 1}],
        "userAddr": user_addr,
        "slippageLimitPercent": 1.0,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            out_amounts = data.get("outAmounts") or []
            if out_amounts:
                return Decimal(int(out_amounts[0])) / Decimal(10**18)
    except Exception:
        return None
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize liquid S, pending rewards, BEETS swap value, and BPT balances.")
    parser.add_argument("--wallet", default=WALLET, help=f"Wallet address (default: {WALLET})")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--bpt", action="append", default=[], help="Optional extra Beets BPT/gauge token address to check")
    args = parser.parse_args()

    wallet = Web3.to_checksum_address(args.wallet)
    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    native_wei = w3.eth.get_balance(wallet)
    native_s = Decimal(native_wei) / Decimal(10**18)

    ws_contract = w3.eth.contract(address=WS_ADDR, abi=ERC20_ABI)
    ws_s = Decimal(ws_contract.functions.balanceOf(wallet).call()) / Decimal(10**18)

    beets_contract = w3.eth.contract(address=BEETS_ADDR, abi=ERC20_ABI)
    beets_wei = beets_contract.functions.balanceOf(wallet).call()
    beets_amt = Decimal(beets_wei) / Decimal(10**18)

    sfc = w3.eth.contract(address=SFC_ADDRESS, abi=SFC_ABI)
    pending_total_s = Decimal("0")
    staked_total_s = Decimal("0")
    for vid in (38, 48):
        staked_total_s += Decimal(sfc.functions.getStake(wallet, vid).call()) / Decimal(10**18)
        pending_total_s += Decimal(sfc.functions.pendingRewards(wallet, vid).call()) / Decimal(10**18)

    beets_quote_s = fetch_odos_quote(BEETS_ADDR, beets_wei, WS_ADDR, wallet) if beets_wei > 0 else Decimal("0")

    print(f"[*] Sonic Mainnet Liquidity Breakdown (block: {w3.eth.block_number})")
    print(f"[*] Wallet: {wallet}\n")
    print(f"  1. Liquid Native S        : {native_s:.8f} S")
    print(f"  2. Liquid Wrapped wS      : {ws_s:.8f} S")
    print(f"  3. SFC Pending Rewards    : {pending_total_s:.8f} S (Validators #38 & #48)")
    if beets_quote_s is not None:
        print(f"  4. BEETS ({beets_amt:.4f}) Quote : ~{beets_quote_s:.8f} S (via Odos v2)")
        est_immediate = native_s + ws_s + pending_total_s + beets_quote_s
    else:
        print(f"  4. BEETS ({beets_amt:.4f}) Quote : [quote unavailable offline/API]")
        est_immediate = native_s + ws_s + pending_total_s

    print(f"\n  => Immediate Liquid Total : ~{est_immediate:.8f} S")
    print(f"  => Locked Staked Principal: {staked_total_s:.8f} S (14-day unbonding if unstaked)")
    print(f"  => Gap to {TARGET_S:.2f} S Target  : ~{max(Decimal('0'), TARGET_S - est_immediate):.8f} S")

    print("\n=== Beets Pool / Staked Token Check ===")
    checks = list(KNOWN_BEETS_CONTRACTS) + [(f"Custom BPT ({b[:10]}...)", b) for b in args.bpt]
    for label, addr_str in checks:
        try:
            c_addr = Web3.to_checksum_address(addr_str)
            if len(bytes(w3.eth.get_code(c_addr))) == 0:
                print(f"  {label:<26}: no contract code at {c_addr}")
                continue
            tok = w3.eth.contract(address=c_addr, abi=ERC20_ABI)
            bal = Decimal(tok.functions.balanceOf(wallet).call()) / Decimal(10**18)
            print(f"  {label:<26}: {bal:.8f}")
        except Exception as exc:
            print(f"  {label:<26}: ERR ({exc})")


if __name__ == "__main__":
    main()
