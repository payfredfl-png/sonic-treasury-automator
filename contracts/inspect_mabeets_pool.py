from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
w3 = Web3(Web3.HTTPProvider(RPC_URL))

MABEETS_ADDRESS = "0x973670ce19594f857a7cd85ee834c7a74a941684"

# Query pool info for pool ID 0
mabeets_abi = [
    {
        "inputs": [{"name": "", "type": "uint256"}],
        "name": "poolInfo",
        "outputs": [
            {"name": "accRewardPerShare", "type": "uint256"},
            {"name": "lastRewardTime", "type": "uint256"},
            {"name": "allocPoint", "type": "uint256"},
            {"name": "poolToken", "type": "address"}
        ],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "poolTokenAddress",
        "outputs": [{"name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function"
    }
]

mabeets = w3.eth.contract(address=w3.to_checksum_address(MABEETS_ADDRESS), abi=mabeets_abi)

print(f"[*] Querying pool config for maBEETS ({MABEETS_ADDRESS})...")

try:
    p_addr = mabeets.functions.poolTokenAddress().call()
    print(f"[+] poolTokenAddress(): {p_addr}")
except Exception as e:
    print(f"[-] poolTokenAddress() failed: {e}")

try:
    info = mabeets.functions.poolInfo(0).call()
    print(f"[+] poolInfo(0) Pool Token: {info[3]}")
except Exception as e:
    print(f"[-] poolInfo(0) failed: {e}")

