from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
w3 = Web3(Web3.HTTPProvider(RPC_URL))

# Addresses
MIGRATOR = "0x5f9a5CD0B77155AC1814EF6Cd9D82dA53d05E386"
MABEETS = "0x973670ce19594f857a7cd85ee834c7a74a941684"

def inspect_address(name, addr):
    code = w3.eth.get_code(w3.to_checksum_address(addr))
    print(f"[*] {name} ({addr}) bytecode length: {len(code)}")

inspect_address("SonicBeetsMigrator", MIGRATOR)
inspect_address("maBEETS Token", MABEETS)

