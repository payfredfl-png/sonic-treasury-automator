from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
EIP1967_ADMIN_SLOT = "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103"

TARGETS = {
    "ProjectsRegistrar": "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f",
    "ProjectsContractsRegistrar": "0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830",
}

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

for name, addr in TARGETS.items():
    cs = Web3.to_checksum_address(addr)
    print(f"=== {name} ({cs}) ===")
    admin_raw = w3.eth.get_storage_at(cs, EIP1967_ADMIN_SLOT).hex()
    print(f"  EIP-1967 Admin slot: {admin_raw}")
    for idx in range(6):
        val = w3.eth.get_storage_at(cs, idx).hex()
        print(f"  Slot {idx}:              {val}")
