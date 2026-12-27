from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
ROUTER = Web3.to_checksum_address("0x6131B5fae19EA4f9D964eAc0408E4408b66337b5")
DEPLOYER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

code = w3.eth.get_code(ROUTER)
bal_s = w3.from_wei(w3.eth.get_balance(ROUTER), "ether")
tx_count = w3.eth.get_transaction_count(ROUTER)

print(f"[*] Router: {ROUTER}")
print(f"[*] Bytecode length: {len(code)} bytes ({'deployed' if len(code) > 0 else 'empty'})")
print(f"[*] Native S balance on router: {bal_s} S")
print(f"[*] Outgoing tx count from router: {tx_count}")
