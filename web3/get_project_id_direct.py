from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
IMPLEMENTATION = "0x00eD801e03fF93476683d7a7A7152A2c15A26518"
DEPLOYER = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"

w3 = Web3(Web3.HTTPProvider(RPC_URL))

# Test common naming conventions for project mapping lookups
signatures = [
    "projectOf(address)",
    "ownerToProject(address)",
    "projectsByOwner(address)",
    "getProjectId(address)",
    "getProjectID(address)",
    "userProject(address)"
]

print("[*] Querying implementation contract for project ID mapping...")
for sig in signatures:
    selector = w3.keccak(text=sig)[:4].hex()
    calldata = selector + DEPLOYER[2:].lower().zfill(64)
    try:
        res = w3.eth.call({
            'to': IMPLEMENTATION,
            'data': calldata
        })
        if res and res != b'\x00' * len(res):
            val = int.from_bytes(res, 'big')
            print(f" [MATCH!] {sig} -> {val}")
    except Exception as e:
        pass
