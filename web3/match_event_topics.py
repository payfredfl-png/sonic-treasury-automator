import argparse
import itertools
from pathlib import Path
from philosophy import get_framework  # noqa: F401
from web3 import Web3

TARGETS = {
    "0x61c5ee84887146a2f33b1fc8cdc07b7e30a30fa7cca39b67019ffea07bcea192": "Topic_A (B & C)",
    "0x7a6d0cd6b72d44002778b44846ea1ceb8082be78030a97a71275c831c485f191": "Topic_B (B only)",
}

DEFAULT_NAMES = [
    # Generic / execution / verification / PQC / bridge / FeeM / tag themes
    "Verified", "Verification", "PqcVerified", "PQCVerified", "QuantumVerified",
    "Executed", "Execute", "CallExecuted", "ActionExecuted", "Triggered",
    "Checked", "Validated", "Confirmed", "Recorded", "Logged", "Emitted",
    "Registered", "Linked", "Bound", "Attested", "Authorized", "Approved",
    "Version", "Build", "Tag", "Id", "Identifier", "Fingerprint", "Hash",
    "Status", "State", "Result", "Outcome", "Event", "Signal", "Pulse",
    "Bridge", "Relay", "Route", "Forward", "Dispatch", "Invoke", "Run",
]

DEFAULT_PARAM_LISTS = [
    "()",
    "(address)",
    "(string)",
    "(bytes)",
    "(bytes32)",
    "(uint256)",
    "(bool)",
    "(address,uint256)",
    "(address,string)",
    "(address,bytes)",
    "(address,bytes32)",
    "(address,bool)",
    "(string,uint256)",
    "(bytes,uint256)",
    "(bytes32,uint256)",
    "(bytes,bytes,uint256)",
    "(address,bytes,bytes,uint256)",
    "(address,string,uint256)",
    "(uint256,string)",
    "(bytes32,address)",
]


def keccak_sig(sig: str) -> str:
    h = Web3.keccak(text=sig).hex()
    return h if h.startswith("0x") else "0x" + h


def generate_candidates(names: list[str], param_lists: list[str], wordlist_path: str | None) -> list[str]:
    seen: set[str] = set()
    sigs: list[str] = []

    def add(s: str) -> None:
        s = s.strip()
        if not s or s.startswith("#"):
            return
        # Normalize spaces around commas if user wrote "(address, uint256)"
        norm = s.replace(", ", ",")
        if norm not in seen:
            seen.add(norm)
            sigs.append(norm)

    for name, params in itertools.product(names, param_lists):
        add(f"{name}{params}")

    if wordlist_path:
        p = Path(wordlist_path).expanduser()
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                add(line)

    return sigs


def main() -> None:
    parser = argparse.ArgumentParser(description="Test candidate Solidity event signatures against target topic0 hashes.")
    parser.add_argument("--wordlist", help="Optional path to newline-delimited candidate signatures (e.g. Foo(address,uint256))")
    parser.add_argument("--extra-names", nargs="*", default=[], help="Additional event base names to combine with parameter lists")
    args = parser.parse_args()

    names = DEFAULT_NAMES + list(args.extra_names)
    candidates = generate_candidates(names, DEFAULT_PARAM_LISTS, args.wordlist)

    target_lower = {k.lower(): v for k, v in TARGETS.items()}
    matches: list[tuple[str, str, str]] = []

    for sig in candidates:
        digest = keccak_sig(sig).lower()
        if digest in target_lower:
            matches.append((sig, digest, target_lower[digest]))

    print(f"[*] Tested {len(candidates)} candidate event signatures against {len(TARGETS)} target topic0 hashes.")
    if matches:
        print("\n[+] MATCHES FOUND:")
        for sig, digest, label in matches:
            print(f"  {label}: {sig} -> {digest}")
    else:
        print("\n[-] No matches in current candidate set.")
        print("    Tip: Add your own event names/types via --extra-names or a --wordlist file (one signature per line).")


if __name__ == "__main__":
    main()
