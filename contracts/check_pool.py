import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

SONIC_RPC = "https://rpc.soniclabs.com"
w3 = Web3(Web3.HTTPProvider(SONIC_RPC))

FACTORY_ADDRESS = "0x1a1236f014f3b58be422997b67b1cbba7fbdcf18"
WS_TOKEN = w3.to_checksum_address("0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38")
USDC_TOKEN = w3.to_checksum_address("0x29219dd400f2Bf60E5a23d13Be72B486D4038894")

FACTORY_ABI = [
    {
        "inputs": [
            {"name": "tokenA", "type": "address"},
            {"name": "tokenB", "type": "address"},
            {"name": "fee", "type": "uint24"}
        ],
        "name": "getPool",
        "outputs": [{"name": "pool", "type": "address"}],
        "stateMutability": "view",
        "type": "function"
    }
]

factory = w3.eth.contract(address=w3.to_checksum_address(FACTORY_ADDRESS), abi=FACTORY_ABI)

fee_tiers = [100, 500, 3000, 10000] # 0.01%, 0.05%, 0.3%, 1.0%

print("Checking wS / USDC pools on Shadow V3 Factory...")
for fee in fee_tiers:
    try:
        pool_addr = factory.functions.getPool(WS_TOKEN, USDC_TOKEN, fee).call()
        if pool_addr != "0x0000000000000000000000000000000000000000":
            print(f"[+] Found Pool at fee tier {fee} ({fee/10000}%): {pool_addr}")
        else:
            print(f"[-] No pool for fee tier {fee}")
    except Exception as e:
        print(f"[!] Error querying fee tier {fee}: {e}")