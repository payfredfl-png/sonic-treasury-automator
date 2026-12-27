from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
PROJECTS_REG = Web3.to_checksum_address("0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f")
CONTRACTS_REG = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")
DEPLOYER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

p_code = w3.eth.get_code(PROJECTS_REG)
c_code = w3.eth.get_code(CONTRACTS_REG)
print(f"[*] ProjectsRegistrar ({PROJECTS_REG}): {len(p_code)} bytes")
print(f"[*] ContractsRegistrar ({CONTRACTS_REG}): {len(c_code)} bytes")

# Encode selfRegister(uint256(1))
sel = w3.keccak(text="selfRegister(uint256)")[:4].hex().removeprefix("0x")
data = "0x" + sel + (1).to_bytes(32, "big").hex()

try:
    raw_ret = w3.eth.call({"from": DEPLOYER, "to": CONTRACTS_REG, "data": data})
    print(f"[+] Raw eth_call to ContractsRegistrar succeeded! Return hex: {raw_ret.hex()} (len={len(raw_ret)})")
except Exception as exc:
    print(f"[-] Raw eth_call to ContractsRegistrar reverted: {exc}")
