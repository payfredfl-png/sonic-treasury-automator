from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
DEPLOYER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")
WS_ADDR = Web3.to_checksum_address("0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38")
TARGET_S = 25.0
GAS_BUFFER_S = 0.1

ERC20_BAL_ABI = [
    {
        "inputs": [{"name": "account", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    }
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

native_s = float(w3.from_wei(w3.eth.get_balance(DEPLOYER), "ether"))
ws_contract = w3.eth.contract(address=WS_ADDR, abi=ERC20_BAL_ABI)
wrapped_s = float(w3.from_wei(ws_contract.functions.balanceOf(DEPLOYER).call(), "ether"))

combined_after_unwrap = native_s + wrapped_s
needed_total = TARGET_S + GAS_BUFFER_S
shortfall_native_only = max(0.0, needed_total - native_s)
shortfall_after_unwrap = max(0.0, needed_total - combined_after_unwrap)

print(f"[*] Account:                  {DEPLOYER}")
print(f"[+] Native S balance:         {native_s:.8f} S")
print(f"[+] Wrapped wS balance:       {wrapped_s:.8f} wS")
print(f"[+] Combined (if wS unwrap):  {combined_after_unwrap:.8f} S")
print(f"[*] Target (25 S + 0.1 gas):  {needed_total:.8f} S")
print(f"[-] Shortfall (native only):  {shortfall_native_only:.8f} S")
print(f"[-] Shortfall (after unwrap): {shortfall_after_unwrap:.8f} S")
