from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
PROJECTS_REGISTRAR = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
DEPLOYER = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"

w3 = Web3(Web3.HTTPProvider(RPC_URL))
latest_block = w3.eth.block_number
print(f"[*] Current Block: {latest_block}")

from_block = max(0, latest_block - 100000)
event_sig_hash = w3.keccak(text="RegistrationCreated(uint256,address)").hex()

try:
    logs = w3.eth.get_logs({
        'fromBlock': from_block,
        'toBlock': 'latest',
        'address': PROJECTS_REGISTRAR,
        'topics': [event_sig_hash, None, '0x000000000000000000000000' + DEPLOYER[2:].lower()]
    })
    print(f"[*] Found {len(logs)} registration events for deployer.")
    for log in logs:
        project_id = int(log['topics'][1].hex(), 16)
        print(f" [+] FeeM Project ID: {project_id} (Tx: {log['transactionHash'].hex()})")
except Exception as e:
    print(f"[-] Error fetching logs: {e}")
