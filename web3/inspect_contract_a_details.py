from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CONTRACT_A = Web3.to_checksum_address("0x612ee9A8c9A28D236efdA9DD1aa76219Af5bEa37")

CANDIDATE_SIGS = [
    "registerMe()",
    "owner()",
    "projectId()",
    "projectID()",
    "getProjectId()",
    "withdraw()",
    "rescue()",
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

code = w3.eth.get_code(CONTRACT_A)
hex_code = code.hex().removeprefix("0x").lower()

print(f"[*] Contract_A: {CONTRACT_A}")
print(f"[*] Bytecode length: {len(code)} bytes\n")

known_map = {
    w3.keccak(text=s)[:4].hex().removeprefix("0x").lower(): s
    for s in CANDIDATE_SIGS
}

# Find all PUSH4 (0x63) opcodes in bytecode
push4_hits = []
i = 0
total_bytes = len(hex_code) // 2
while i < total_bytes:
    op = int(hex_code[i * 2 : i * 2 + 2], 16)
    if op == 0x63 and i + 4 < total_bytes:
        sel = hex_code[(i + 1) * 2 : (i + 5) * 2]
        push4_hits.append((i, sel, known_map.get(sel, "unknown")))
        i += 5
    elif 0x60 <= op <= 0x7F:
        push_len = op - 0x5F
        i += 1 + push_len
    else:
        i += 1

print("[*] All PUSH4 selectors found in Contract_A:")
for offset, sel, name in push4_hits:
    print(f"    offset 0x{offset:04x} -> 0x{sel} ({name})")

# Search for 32-byte constants (PUSH32 = 0x7f) in bytecode
print("\n[*] PUSH32 (0x7f) constants in Contract_A:")
i = 0
found_push32 = False
while i < total_bytes:
    op = int(hex_code[i * 2 : i * 2 + 2], 16)
    if op == 0x7F and i + 32 < total_bytes:
        val_hex = hex_code[(i + 1) * 2 : (i + 33) * 2]
        val_int = int(val_hex, 16)
        print(f"    offset 0x{i:04x} -> 0x{val_hex} (uint256: {val_int})")
        found_push32 = True
        i += 33
    elif 0x60 <= op <= 0x7F:
        push_len = op - 0x5F
        i += 1 + push_len
    else:
        i += 1

if not found_push32:
    print("    [-] No PUSH32 constants found.")
