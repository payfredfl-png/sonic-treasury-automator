import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

IMPLEMENTATIONS = {
    "ProjectsRegistrar_Impl": "0x00eD801e03fF93476683d7a7A7152A2c15A26518",
    "ContractsRegistrar_Impl": "0x08bdF8C330C9F7b3cE9D5BEB7BE8D8e5D48B1422",
}

DEFAULT_CANDIDATES = [
    # AccessControl & Pausable & UUPS & ERC165
    "DEFAULT_ADMIN_ROLE()",
    "hasRole(bytes32,address)",
    "getRoleAdmin(bytes32)",
    "grantRole(bytes32,address)",
    "revokeRole(bytes32,address)",
    "renounceRole(bytes32,address)",
    "paused()",
    "pause()",
    "unpause()",
    "proxiableUUID()",
    "upgradeTo(address)",
    "upgradeToAndCall(address,bytes)",
    "supportsInterface(bytes4)",
    "owner()",
    "transferOwnership(address)",
    "renounceOwnership()",
    "initialize()",
    "initialize(address)",

    # Common registrar / project / contract / FeeM candidate signatures
    "registrationFee()",
    "fee()",
    "deposit()",
    "minDeposit()",
    "feemCore()",
    "feeMCore()",
    "projectsRegistrar()",
    "contractsRegistrar()",
    "registerProject(address)",
    "registerProject(address,string)",
    "registerProject(string,address)",
    "createProject(address)",
    "createProject(string,address)",
    "registerContract(uint256,address)",
    "registerContract(address,uint256)",
    "registerContract(address)",
    "registerContracts(uint256,address[])",
    "addContract(uint256,address)",
    "linkContract(uint256,address)",
    "projectOf(address)",
    "contractToProject(address)",
    "getProject(uint256)",
    "projects(uint256)",
    "projectCount()",
    "isRegistered(address)",
    "isContractRegistered(address)",
    "setRewardsRecipient(uint256,address)",
    "setRewardRecipient(uint256,address)",
    "rewardsRecipient(uint256)",
]


def extract_push4_selectors(code: bytes) -> set[str]:
    selectors: set[str] = set()
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            if w == 4 and len(imm) == 4:
                selectors.add("0x" + imm.hex().lower())
            i += 1 + w
        else:
            i += 1
    return selectors


def selector_of(sig: str) -> str:
    h = Web3.keccak(text=sig).hex()
    if not h.startswith("0x"):
        h = "0x" + h
    return h[:10].lower()


def load_candidates(extra_file: str | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for s in DEFAULT_CANDIDATES:
        clean = s.strip()
        if clean and not clean.startswith("#") and clean not in seen:
            seen.add(clean)
            out.append(clean)
    if extra_file:
        with open(extra_file, "r", encoding="utf-8") as fh:
            for line in fh:
                clean = line.strip()
                if clean and not clean.startswith("#") and clean not in seen:
                    seen.add(clean)
                    out.append(clean)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Match candidate function signatures against PUSH4 selectors.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--signatures-file", default=None, help="Optional text file with extra fn(type1,type2) lines")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    candidates = load_candidates(args.signatures_file)
    by_sel: dict[str, list[str]] = {}
    for sig in candidates:
        sel = selector_of(sig)
        by_sel.setdefault(sel, []).append(sig)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Loaded {len(candidates)} candidate signatures ({len(by_sel)} unique 4-byte selectors)\n")

    for label, raw_addr in IMPLEMENTATIONS.items():
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        push4_set = extract_push4_selectors(code)
        matches = sorted(by_sel.keys() & push4_set)

        print(f"=== {label}: {addr} (PUSH4 selectors={len(push4_set)}) ===")
        if not matches:
            print("  No matches in current candidate list.\n")
            continue
        for sel in matches:
            for sig in by_sel[sel]:
                print(f"  [MATCH] {sel} -> {sig}")
        print()


if __name__ == "__main__":
    main()
