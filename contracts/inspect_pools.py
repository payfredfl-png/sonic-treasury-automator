from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

import json
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
w3 = Web3(Web3.HTTPProvider(RPC_URL))

# Balancer V3 / Beets Vault Router on Sonic
VAULT_ROUTER = "0x7b52D5ef006E59e3227629f97F182D6442380bb6"

print(f"[*] Inspecting Beets Router / Vault on Sonic: {VAULT_ROUTER}")
code = w3.eth.get_code(w3.to_checksum_address(VAULT_ROUTER))
print(f"[+] Vault Router Bytecode Length: {len(code)}")

# Let's check recent block gas price and network sync
block = w3.eth.get_block('latest')
print(f"[+] Current Block Number: {block['number']}")
print(f"[+] Base Fee: {w3.from_wei(block.get('baseFeePerGas', 0), 'gwei')} gwei")

