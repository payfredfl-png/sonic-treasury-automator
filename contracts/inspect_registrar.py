from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
PROJECTS_REGISTRAR = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
DEPLOYER = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"

w3 = Web3(Web3.HTTPProvider(RPC_URL))

code = w3.eth.get_code(PROJECTS_REGISTRAR)
print(f"[*] ProjectsRegistrar Bytecode Size: {len(code)} bytes")

# Query logs for this contract involving the deployer
logs = w3.eth.get_logs({
    'fromBlock': 0,
    'toBlock': 'latest',
    'address': PROJECTS_REGISTRAR,
})
print(f"[*] Total logs found on ProjectsRegistrar: {len(logs)}")

for log in logs:
    # Check if deployer address is in topics or data
    if DEPLOYER[2:].lower() in log['data'].lower() or any(DEPLOYER[2:].lower() in t.hex().lower() for t in log['topics']):
        print(f" [+] Found deployer in log at block {log['blockNumber']}, tx: {log['transactionHash'].hex()}")

