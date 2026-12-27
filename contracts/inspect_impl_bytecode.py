from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
IMPLEMENTATION = "0x00eD801e03fF93476683d7a7A7152A2c15A26518"

w3 = Web3(Web3.HTTPProvider(RPC_URL))
code = w3.eth.get_code(IMPLEMENTATION).hex()

print(f"[*] Total bytecode length: {len(code)}")

# Look for common function selector pushes in bytecode (e.g., PUSH4 followed by 4 bytes)
import re
selectors = set()
for match in re.finditer(r'63([0-9a-fA-F]{8})', code):
    selectors.add(match.group(1))

print(f"[*] Found {len(selectors)} unique function selectors in implementation bytecode:")
for sel in sorted(selectors):
    print(f"  -> 0x{sel}")
