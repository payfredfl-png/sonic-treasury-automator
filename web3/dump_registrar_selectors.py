import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

REGISTRAR_IMPLS = {
    "ProjectsRegistrar_Impl": "0x00eD801e03fF93476683d7a7A7152A2c15A26518",
    "ContractsRegistrar_Impl": "0x08bdF8C330C9F7b3cE9D5BEB7BE8D8e5D48B1422",
}

CANDIDATES = [
    # FeeM / project / contract registration candidates
    "register(address,address,string,string)",
    "selfRegister(uint256)",
    "registrationFee()",
    "fee()",
    "paused()",
    "pause()",
    "unpause()",
    "owner()",
    "transferOwnership(address)",
    "renounceOwnership()",
    "initialize(address)",
    "initialize(address,uint256)",
    "grantRole(bytes32,address)",
    "revokeRole(bytes32,address)",
    "renounceRole(bytes32,address)",
    "hasRole(bytes32,address)",
    "getRoleAdmin(bytes32)",
    "DEFAULT_ADMIN_ROLE()",
    "projects(uint256)",
    "projectCount()",
    "getProject(uint256)",
    "getProjectId(address)",
    "projectIdOf(address)",
    "contractToProject(address)",
    "getContractProject(address)",
    "isContractRegistered(address)",
    "proxiableUUID()",
    "upgradeTo(address)",
    "upgradeToAndCall(address,bytes)",
]


def extract_push4_ordered(code: bytes) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            if w == 4 and len(imm) == 4:
                sel = "0x" + imm.hex().lower()
                if sel not in seen:
                    seen.add(sel)
                    out.append(sel)
            i += 1 + w
        else:
            i += 1
    return out


def sel_of(sig: str) -> str:
    h = Web3.keccak(text=sig).hex()
    if not h.startswith("0x"):
        h = "0x" + h
    return h[:10].lower()


def main() -> None:
    parser = argparse.ArgumentParser(description="Dump all PUSH4 selectors from ProjectsRegistrar_Impl and ContractsRegistrar_Impl.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    by_sel: dict[str, list[str]] = {}
    for sig in CANDIDATES:
        by_sel.setdefault(sel_of(sig), []).append(sig)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")

    for label, raw_addr in REGISTRAR_IMPLS.items():
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        selectors = extract_push4_ordered(code)
        print(f"\n=== {label}: {addr} ({len(code)} bytes, {len(selectors)} unique PUSH4 selectors) ===")
        for idx, sel in enumerate(selectors, start=1):
            matches = by_sel.get(sel, [])
            suffix = f"  ({', '.join(matches)})" if matches else ""
            print(f"  {idx:>2}. {sel}{suffix}")


if __name__ == "__main__":
    main()
