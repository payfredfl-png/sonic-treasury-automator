from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"

CREATION_TXS = {
    "Contract_C_Creation": "0xb3bedf591a2cee38a8fffc51ecf85b475297cea7ddd8173a6ebfc5b9c4290a67",
    "Contract_B_Creation": "0xd633cfaeed6fe92be044d0ac3fdf3afe6f0935b18b3cf3e785f47e7bdfa549e5",
}


def hex_byte_len(val) -> int:
    if val is None:
        return 0
    raw = val.hex() if hasattr(val, "hex") else str(val)
    clean = raw.removeprefix("0x")
    return len(clean) // 2


def fmt_gwei(wei_val):
    if wei_val is None:
        return "None"
    return f"{wei_val} wei ({Web3.from_wei(wei_val, 'gwei')} gwei)"


def main() -> None:
    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id})\n")

    for label, tx_hash in CREATION_TXS.items():
        tx = w3.eth.get_transaction(tx_hash)
        rcpt = w3.eth.get_transaction_receipt(tx_hash)

        input_field = tx.get("input") if tx.get("input") is not None else tx.get("data")
        input_bytes = hex_byte_len(input_field)

        gas_price = tx.get("gasPrice")
        eff_gas_price = rcpt.get("effectiveGasPrice")
        max_fee = tx.get("maxFeePerGas")
        max_prio = tx.get("maxPriorityFeePerGas")
        status = rcpt.get("status")
        gas_used = rcpt.get("gasUsed")
        created_addr = rcpt.get("contractAddress")

        print(f"=== {label} ===")
        print(f"  Tx Hash            : {tx_hash}")
        print(f"  Block / From / Nonce: {tx.get('blockNumber')} | {tx.get('from')} | nonce={tx.get('nonce')}")
        print(f"  Receipt Status     : {status} ({'SUCCESS' if status == 1 else 'REVERTED/FAILED'})")
        print(f"  Created Contract   : {created_addr}")
        print(f"  Gas Price          : {fmt_gwei(gas_price)}")
        print(f"  Effective Gas Price: {fmt_gwei(eff_gas_price)}")
        if max_fee is not None or max_prio is not None:
            print(f"  EIP-1559 Fees      : maxFee={fmt_gwei(max_fee)} | maxPriority={fmt_gwei(max_prio)}")
        print(f"  Gas Used / Limit   : {gas_used} / {tx.get('gas')}")
        print(f"  Input Data Length  : {input_bytes} bytes (initcode + encoded constructor args)")
        print()


if __name__ == "__main__":
    main()
