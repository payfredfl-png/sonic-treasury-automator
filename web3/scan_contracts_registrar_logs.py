from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CONTRACTS_REG = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")
WINDOW_BLOCKS = 25

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

latest = w3.eth.block_number
from_block = max(0, latest - WINDOW_BLOCKS)

print(f"[*] Target: {CONTRACTS_REG} (Chain ID: {w3.eth.chain_id})")
print(f"[*] Scanning narrow block window: {from_block}..{latest} ({WINDOW_BLOCKS + 1} blocks)")

logs = w3.eth.get_logs({
    "address": CONTRACTS_REG,
    "fromBlock": from_block,
    "toBlock": latest,
})

print(f"[+] Returned {len(logs)} log(s)")
for idx, lg in enumerate(logs, start=1):
    topics = [t.hex() if hasattr(t, "hex") else str(t) for t in lg.get("topics", [])]
    data_hex = lg["data"].hex() if hasattr(lg.get("data"), "hex") else str(lg.get("data", "0x"))
    tx_hash = lg["transactionHash"].hex() if hasattr(lg.get("transactionHash"), "hex") else str(lg.get("transactionHash", ""))
    print(f"\n  [{idx}] Block: {lg['blockNumber']} | Tx: {tx_hash}")
    print(f"      Topics ({len(topics)}): {topics}")
    print(f"      Data: {data_hex}")
