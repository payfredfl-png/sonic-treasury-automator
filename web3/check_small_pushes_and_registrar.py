from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CONTRACT_A = Web3.to_checksum_address("0x612ee9A8c9A28D236efdA9DD1aa76219Af5bEa37")
CONTRACTS_REGISTRAR = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

reg_code = w3.eth.get_code(CONTRACTS_REGISTRAR)
print(f"[*] ProjectsContractsRegistrar ({CONTRACTS_REGISTRAR}): {len(reg_code)} bytes")

hex_code = w3.eth.get_code(CONTRACT_A).hex().removeprefix("0x").lower()
total_bytes = len(hex_code) // 2

print(f"\n[*] PUSH1-PUSH4 literals in Contract_A ({CONTRACT_A}):")
i = 0
while i < total_bytes:
    op = int(hex_code[i * 2 : i * 2 + 2], 16)
    if 0x60 <= op <= 0x63:
        push_len = op - 0x5F
        if i + 1 + push_len <= total_bytes:
            val_hex = hex_code[(i + 1) * 2 : (i + 1 + push_len) * 2]
            val_int = int(val_hex, 16)
            if op != 0x63:  # skip 4-byte selectors already listed
                print(f"    offset 0x{i:04x} PUSH{push_len}: 0x{val_hex} (int: {val_int})")
        i += 1 + push_len
    elif 0x64 <= op <= 0x7F:
        i += 1 + (op - 0x5F)
    else:
        i += 1
