import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

MABEETS_ADDR = "0x973670ce19594F857A7cD85EE834c7a74a941684"

CANDIDATES = [
    # Reliquary / position / deposit / withdraw / harvest candidates
    "getPositionForId(uint256)",
    "getPosition(uint256)",
    "position(uint256)",
    "positions(uint256)",
    "relicPositions(uint256)",
    "userPositions(address)",
    "tokenOfOwnerByIndex(address,uint256)",
    "tokenByIndex(uint256)",
    "ownerOf(uint256)",
    "balanceOf(address)",
    "tokenURI(uint256)",
    "deposit(uint256,uint256)",
    "deposit(uint256,uint256,address)",
    "withdraw(uint256,uint256)",
    "withdraw(uint256,uint256,address)",
    "withdrawAndHarvest(uint256,uint256,address)",
    "emergencyWithdraw(uint256,address)",
    "harvest(uint256,address)",
    "claim(uint256,address)",
    "claimRewards(uint256,address)",
    "pendingReward(uint256)",
    "pendingRewards(uint256)",
    "levelOnUpdate(uint256)",
    "level(uint256)",
    "poolToken()",
    "reliquary()",
    "pause()",
    "unpause()",
    "paused()",
    "owner()",
    "grantRole(bytes32,address)",
    "hasRole(bytes32,address)",
]


def extract_push4_selectors(code: bytes) -> list[str]:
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
    parser = argparse.ArgumentParser(description="Extract PUSH4 selectors and match position/withdraw signatures on maBEETS.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    addr = Web3.to_checksum_address(MABEETS_ADDR)
    code = bytes(w3.eth.get_code(addr))
    push4_list = extract_push4_selectors(code)
    push4_set = set(push4_list)

    by_sel: dict[str, list[str]] = {}
    for sig in CANDIDATES:
        by_sel.setdefault(sel_of(sig), []).append(sig)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Target : {addr} ({len(code)} bytes, {len(push4_list)} unique PUSH4 selectors)\n")

    print("=== Candidate Matches ===")
    for sel, sigs in by_sel.items():
        if sel in push4_set:
            for sig in sigs:
                print(f"  [MATCH] {sel} -> {sig}")

    print("\n=== All PUSH4 Selectors in Bytecode ===")
    for idx, sel in enumerate(push4_list, start=1):
        matched_names = [s for s in by_sel.get(sel, [])]
        suffix = f"  ({', '.join(matched_names)})" if matched_names else ""
        print(f"  {idx:>2}. {sel}{suffix}")


if __name__ == "__main__":
    main()
