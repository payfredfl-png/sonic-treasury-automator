from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
PROJECTS_REG = Web3.to_checksum_address("0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f")
CONTRACTS_REG = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")
EIP1967_IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc54"

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

slot_val = w3.eth.get_storage_at(CONTRACTS_REG, EIP1967_IMPL_SLOT)
impl_hex = slot_val.hex().removeprefix("0x")
impl_addr = Web3.to_checksum_address("0x" + impl_hex[-40:]) if int(impl_hex, 16) != 0 else None

print(f"[*] ProjectsContractsRegistrar Proxy: {CONTRACTS_REG}")
print(f"[+] EIP-1967 Implementation Slot: {EIP1967_IMPL_SLOT}")
print(f"[+] Implementation Address:       {impl_addr}")

latest = w3.eth.block_number
start_block = max(0, latest - 25)
print(f"\n[*] Testing narrow eth_getLogs ({start_block}..{latest}) on {PROJECTS_REG}...")
try:
    logs = w3.eth.get_logs({
        "address": PROJECTS_REG,
        "fromBlock": start_block,
        "toBlock": latest,
    })
    print(f"[+] Narrow getLogs succeeded! Returned {len(logs)} log(s).")
    for lg in logs:
        print("    -", lg["transactionHash"].hex(), "block:", lg["blockNumber"])
except Exception as exc:
    print(f"[-] Narrow getLogs error: {exc}")
