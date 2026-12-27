from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

import requests
from eth_utils import keccak

RPC_URL = "https://sonic.drpc.org"
CONTRACT_ADDR = "0x612ee9A8c9A28D236efdA9DD1aa76219Af5bEa37"

sig = "verifyMLDSA65(bytes,bytes,bytes32)"
selector = keccak(text=sig)[:4].hex()
print(f"[*] Function: {sig}")
print(f"[*] Computed Selector: 0x{selector}")
print(f"[*] Target Vault: {CONTRACT_ADDR}\n")

# Using cast or web3.py is recommended for dynamic bytes ABI encoding.
payload = {
    "jsonrpc": "2.0",
    "method": "eth_call",
    "params": [{
        "to": CONTRACT_ADDR,
        "data": f"0x{selector}"
    }, "latest"],
    "id": 1
}

resp = requests.post(RPC_URL, json=payload).json()
print(f"[*] RPC Response: {resp}")
