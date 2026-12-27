import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
PROJECTS_PROXY = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
FEE_WEI = 25 * 10**18  # 25.0 S registrationFee()

REGISTER_ABI = [
    {
        "name": "register",
        "type": "function",
        "stateMutability": "payable",
        "inputs": [
            {"name": "owner", "type": "address"},
            {"name": "rewardsRecipient", "type": "address"},
            {"name": "metadataUri", "type": "string"},
            {"name": "disputeContact", "type": "string"},
        ],
        "outputs": [{"name": "", "type": "uint256"}],
    }
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only simulation of register(address,address,string,string).")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--sender", default=DEFAULT_WALLET, help="Sender / owner / rewardsRecipient address")
    parser.add_argument("--metadata-uri", default="https://example.com/feem-metadata.json", help="HTTPS metadata JSON URL")
    parser.add_argument("--dispute-contact", default="https://github.com/payfredfl-png", help="Dispute contact string")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    sender = Web3.to_checksum_address(args.sender)
    proxy = Web3.to_checksum_address(PROJECTS_PROXY)
    contract = w3.eth.contract(address=proxy, abi=REGISTER_ABI)

    calldata = contract.encode_abi(
        "register",
        args=[sender, sender, args.metadata_uri, args.dispute_contact],
    )

    bal_wei = w3.eth.get_balance(sender)
    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Sender balance : {Decimal(bal_wei) / Decimal(10**18):.8f} S")
    print(f"[*] Deposit value  : {Decimal(FEE_WEI) / Decimal(10**18):.8f} S ({FEE_WEI} wei)")
    print(f"[*] Selector       : {calldata[:10]}")
    print(f"[*] Calldata bytes : {(len(calldata) - 2) // 2}\n")

    tx_params = {
        "from": sender,
        "to": proxy,
        "value": FEE_WEI,
        "data": calldata,
    }

    try:
        ret = bytes(w3.eth.call(tx_params))
        minted_id = int.from_bytes(ret[:32].rjust(32, b"\x00"), "big") if ret else None
        print(f"  eth_call dry-run     -> OK (raw=0x{ret.hex()}, simulated_projectId={minted_id})")
    except Exception as exc:
        print(f"  eth_call dry-run     -> <revert/err: {exc.__class__.__name__}: {exc}>")

    try:
        gas_est = w3.eth.estimate_gas(tx_params)
        print(f"  eth_estimate_gas     -> {gas_est} gas")
    except Exception as exc:
        print(f"  eth_estimate_gas     -> <revert/err: {exc.__class__.__name__}: {exc}>")


if __name__ == "__main__":
    main()
