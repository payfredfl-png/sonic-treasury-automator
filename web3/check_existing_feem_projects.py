from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
PROJECTS_REG = Web3.to_checksum_address("0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f")
DEPLOYER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

ZERO_ARG_GETTERS = [
    "projectCount()",
    "totalProjects()",
    "nextProjectId()",
    "owner()",
    "fee()",
    "registrationFee()",
]

ADDR_ARG_GETTERS = [
    "projectsOf(address)",
    "getProjectsByOwner(address)",
    "ownerProjects(address)",
    "balanceOf(address)",
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

print(f"[*] Probing ProjectsRegistrar ({PROJECTS_REG}) for existing project info...\n")

for sig in ZERO_ARG_GETTERS:
    sel = w3.keccak(text=sig)[:4].hex().removeprefix("0x")
    try:
        out = w3.eth.call({"to": PROJECTS_REG, "data": "0x" + sel})
        if len(out) >= 32:
            val = int.from_bytes(out[-32:], "big")
            print(f"    [+] {sig:24s} -> uint={val} (raw={out.hex()})")
    except Exception:
        pass

dep_hex = DEPLOYER.lower().removeprefix("0x").rjust(64, "0")
for sig in ADDR_ARG_GETTERS:
    sel = w3.keccak(text=sig)[:4].hex().removeprefix("0x")
    try:
        out = w3.eth.call({"to": PROJECTS_REG, "data": "0x" + sel + dep_hex})
        print(f"    [+] {sig:24s} [Deployer] -> len={len(out)} bytes | raw={out.hex()}")
    except Exception:
        pass

# Check projects(uint256) for IDs 1..10
proj_sel = w3.keccak(text="projects(uint256)")[:4].hex().removeprefix("0x")
for pid in range(1, 11):
    data = "0x" + proj_sel + pid.to_bytes(32, "big").hex()
    try:
        out = w3.eth.call({"to": PROJECTS_REG, "data": data})
        if len(out) >= 32 and int.from_bytes(out[:32], "big") != 0:
            print(f"    [+] projects({pid}) -> {out.hex()}")
    except Exception:
        pass
