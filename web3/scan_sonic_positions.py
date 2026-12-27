import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146
DEFAULT_WALLET = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")
SFC_ADDRESS = Web3.to_checksum_address("0xFC00FACE00000000000000000000000000000000")

TOKENS = [
    ("wS (Wrapped Sonic)", "0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38", 18),
    ("stS (Beets Staked Sonic)", "0xE5DA20F15420aD15DE0fa650600aFc998bbE3955", 18),
    ("BEETS", "0x2D0E0814E62D80056181F5cd932274405966e4f0", 18),
    ("USDC.e", "0x29219dd400f2Bf60E5a23d13Be72B486D4038894", 6),
    ("scUSD", "0xd3DCe716f3eF535C5Ff8d041c1A41C3bd89b97aE", 6),
    ("WETH", "0x50c42dEAcD8Fc9773493ED674b675bE577f2634b", 18),
]

ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "account", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    }
]

SFC_ABI = [
    {
        "inputs": [
            {"name": "delegator", "type": "address"},
            {"name": "toValidatorID", "type": "uint256"},
        ],
        "name": "getStake",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "delegator", "type": "address"},
            {"name": "toValidatorID", "type": "uint256"},
        ],
        "name": "pendingRewards",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "lastValidatorID",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan Sonic ERC-20 balances (stS, BEETS, stables) and SFC stakes.")
    parser.add_argument("--address", default=DEFAULT_WALLET, help=f"Wallet to scan (default: {DEFAULT_WALLET})")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--max-validator-id", type=int, default=60, help="Max SFC validator ID to probe (default: 60)")
    args = parser.parse_args()

    wallet = Web3.to_checksum_address(args.address)
    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID}) at {args.rpc_url}")

    native_s = Decimal(w3.eth.get_balance(wallet)) / Decimal(10**18)
    print(f"[*] Connected to Sonic Mainnet (block: {w3.eth.block_number})")
    print(f"[*] Wallet: {wallet}")
    print(f"[*] Native S: {native_s:.8f} S\n")

    print("=== Key Sonic & Beets Tokens ===")
    for label, addr_str, decimals in TOKENS:
        token = w3.eth.contract(address=Web3.to_checksum_address(addr_str), abi=ERC20_ABI)
        try:
            raw = token.functions.balanceOf(wallet).call()
            human = Decimal(raw) / Decimal(10**decimals)
            flag = " <-- NON-ZERO" if raw > 0 else ""
            print(f"  {label:<26}: {human:.8f}{flag}")
        except Exception as exc:
            print(f"  {label:<26}: ERR ({exc})")

    print("\n=== Sonic SFC Validator Delegations & Pending Rewards ===")
    sfc = w3.eth.contract(address=SFC_ADDRESS, abi=SFC_ABI)
    try:
        last_id = min(sfc.functions.lastValidatorID().call(), args.max_validator_id)
    except Exception:
        last_id = args.max_validator_id

    found_stake = False
    for vid in range(1, last_id + 1):
        try:
            stake_wei = sfc.functions.getStake(wallet, vid).call()
            rew_wei = sfc.functions.pendingRewards(wallet, vid).call()
            if stake_wei > 0 or rew_wei > 0:
                found_stake = True
                stake_s = Decimal(stake_wei) / Decimal(10**18)
                rew_s = Decimal(rew_wei) / Decimal(10**18)
                print(f"  Validator #{vid:<3} -> Staked: {stake_s:.8f} S | Pending Rewards: {rew_s:.8f} S")
        except Exception:
            continue

    if not found_stake:
        print(f"  No active SFC stakes or pending rewards found in validator IDs 1..{last_id}.")


if __name__ == "__main__":
    main()
