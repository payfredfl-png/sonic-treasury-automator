from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
ROUTER = Web3.to_checksum_address("0x6131B5fae19EA4f9D964eAc0408E4408b66337b5")
DEPLOYER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

TOKENS = {
    "wS (Wrapped Sonic)": "0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38",
    "USDC.e": "0x29219dd400f2Bf60E5a23d13Be72B486D4038894",
}

ROUTER_ABI = [
    {
        "inputs": [],
        "name": "owner",
        "outputs": [{"internalType": "address", "name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "WETH",
        "outputs": [{"internalType": "address", "name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
]

ERC20_ABI = [
    {"inputs": [], "name": "symbol", "outputs": [{"type": "string"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "decimals", "outputs": [{"type": "uint8"}], "stateMutability": "view", "type": "function"},
    {
        "inputs": [{"name": "account", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "owner", "type": "address"}, {"name": "spender", "type": "address"}],
        "name": "allowance",
        "outputs": [{"type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

router = w3.eth.contract(address=ROUTER, abi=ROUTER_ABI)
ws_addr = router.functions.WETH().call()

print(f"[*] Target Router: {ROUTER} (Chain ID: {w3.eth.chain_id})")
print(f"[+] owner(): {router.functions.owner().call()}")
print(f"[+] WETH() (Wrapped S): {ws_addr}")

print("\n[*] Checking Deployer Balances & Allowances to KyberSwap Router:")
for label, addr in TOKENS.items():
    token = w3.eth.contract(address=Web3.to_checksum_address(addr), abi=ERC20_ABI)
    try:
        sym = token.functions.symbol().call()
        dec = token.functions.decimals().call()
        bal = token.functions.balanceOf(DEPLOYER).call() / (10**dec)
        allow = token.functions.allowance(DEPLOYER, ROUTER).call()
        allow_fmt = "MAX_UINT256 (Unlimited)" if allow >= 2**255 else f"{allow / (10**dec)} {sym}"
        print(f"    {sym:8s} ({addr}) | Balance: {bal} | Router Allowance: {allow_fmt}")
    except Exception as exc:
        print(f"    {label:8s} ({addr}) -> Read failed: {exc}")
