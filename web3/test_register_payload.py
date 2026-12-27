from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
PROJECTS_REGISTRAR = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
DEPLOYER = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"

w3 = Web3(Web3.HTTPProvider(RPC_URL))

abi = [
    {
        "inputs": [
            {"internalType": "address", "name": "owner", "type": "address"},
            {"internalType": "address", "name": "rewardsRecipient", "type": "address"},
            {"internalType": "string", "name": "metadataUri", "type": "string"},
            {"internalType": "string", "name": "disputeContact", "type": "string"}
        ],
        "name": "register",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]

contract = w3.eth.contract(address=PROJECTS_REGISTRAR, abi=abi)

try:
    data = contract.encode_abi(
        abi_element_identifier="register",
        args=[DEPLOYER, DEPLOYER, "https://example.com/metadata", "contact@example.com"]
    )
    
    res = w3.eth.call({
        'from': DEPLOYER,
        'to': PROJECTS_REGISTRAR,
        'data': data
    })
    print(f"[+] Simulation result: {res.hex()}")
except Exception as e:
    print(f"[-] Simulation reverted with: {e}")
