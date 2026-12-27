from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CONTRACT_A = Web3.to_checksum_address("0x612ee9A8c9A28D236efdA9DD1aa76219Af5bEa37")
CALLER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

ABI = [
    {
        "inputs": [],
        "name": "registerMe",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    }
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

c = w3.eth.contract(address=CONTRACT_A, abi=ABI)
fn = c.functions.registerMe()

try:
    est = fn.estimate_gas({"from": CALLER})
    print(f"[+] registerMe() estimate_gas succeeded from {CALLER}: {est} gas")
except Exception as exc:
    print(f"[-] registerMe() estimate_gas reverted/failed from {CALLER}: {exc}")
