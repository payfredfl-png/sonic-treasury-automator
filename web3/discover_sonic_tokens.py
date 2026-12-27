from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

import json
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
w3 = Web3(Web3.HTTPProvider(RPC_URL))
ACCOUNT = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"

BEETS_ADDRESS = "0x2D0E0814E62D80056181F5cd932274405966e4f0"

erc20_abi = [
    {"constant": True, "inputs": [], "name": "symbol", "outputs": [{"name": "", "type": "string"}], "type": "function"},
    {"constant": True, "inputs": [{"name": "_owner", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "balance", "type": "uint256"}], "type": "function"}
]

print(f"[*] Checking BEETS native token on Sonic...")
beets = w3.eth.contract(address=w3.to_checksum_address(BEETS_ADDRESS), abi=erc20_abi)
bal = beets.functions.balanceOf(w3.to_checksum_address(ACCOUNT)).call()
print(f"[+] Liquid BEETS Balance: {w3.from_wei(bal, 'ether')} BEETS")

