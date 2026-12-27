from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
FEEM_CORE = Web3.to_checksum_address("0x0B5f073135dF3f5671710F08b08C0c9258aECc35")
PROJECTS_REG = Web3.to_checksum_address("0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f")

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

print(f"=== FeeM_Core ({FEEM_CORE}) Slots 0..5 ===")
for idx in range(6):
    raw = w3.eth.get_storage_at(FEEM_CORE, idx).hex()
    val_int = int(raw, 16)
    print(f"  Slot {idx}: {raw} (uint={val_int})")

print(f"\n=== ProjectsRegistrar ({PROJECTS_REG}) Slots 1..3 Decoded ===")
for idx in (1, 2, 3):
    raw = w3.eth.get_storage_at(PROJECTS_REG, idx).hex()
    wei = int(raw, 16)
    s_val = w3.from_wei(wei, "ether")
    print(f"  Slot {idx}: {wei} wei ({s_val} S)")
