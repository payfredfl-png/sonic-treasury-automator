from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://rpc.soniclabs.com"
DEPLOYER = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
PROJECTS_REGISTRAR = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"

w3 = Web3(Web3.HTTPProvider(RPC_URL))

# Let's check nonce and inspect recent blocks or events involving the ProjectsRegistrar and deployer
current_block = w3.eth.block_number
print(f"[*] Current Block: {current_block}")

# Let's search logs emitted by ProjectsRegistrar for this deployer
# Project registered event usually has topics or we can look up past transactions if we know transaction hashes.
# Let's query logs from block current_block - 2000 to current_block
try:
    logs = w3.eth.get_logs({
        'fromBlock': max(0, current_block - 2000),
        'toBlock': 'latest',
        'address': PROJECTS_REGISTRAR
    })
    print(f"[*] Found {len(logs)} logs from ProjectsRegistrar")
    for log in logs:
        print(f"Log in tx {log['transactionHash'].hex()} at block {log['blockNumber']}: topics={[t.hex() for t in log['topics']]} data={log['data'].hex()}")
except Exception as e:
    print(f"[-] Error fetching logs: {e}")
