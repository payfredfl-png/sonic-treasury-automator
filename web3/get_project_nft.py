from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
PROJECTS_REGISTRAR = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
DEPLOYER = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"

w3 = Web3(Web3.HTTPProvider(RPC_URL))

abi = [
    {
        "inputs": [{"internalType": "address", "name": "owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "address", "name": "owner", "type": "address"},
            {"internalType": "uint256", "name": "index", "type": "uint256"}
        ],
        "name": "tokenOfOwnerByIndex",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function"
    }
]

registrar = w3.eth.contract(address=PROJECTS_REGISTRAR, abi=abi)

try:
    balance = registrar.functions.balanceOf(DEPLOYER).call()
    print(f"[+] NFT/Project Balance: {balance}")
    if balance > 0:
        project_id = registrar.functions.tokenOfOwnerByIndex(DEPLOYER, 0).call()
        print(f"[+] Found Project ID (Token ID): {project_id}")
except Exception as e:
    print(f"[-] NFT query failed: {e}")
