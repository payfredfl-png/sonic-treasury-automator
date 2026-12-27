from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

#!/usr/bin/env python3
import requests
import json
from web3 import Web3

# --- CONFIGURATION ---
API_URL = "http://127.0.0.1:8000/pqc/attest"
RPC_URL = "https://rpc.soniclabs.com"
CONTRACT_ADDRESS = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
PRIVATE_KEY = "0xa13f83df081bb572f9e7b1a5969a3b4c2049f9093cb086e18250585e347ef6bf"

CONTRACT_ABI = [
    {
        "inputs": [
            {"internalType": "bytes32", "name": "anchorHash", "type": "bytes32"},
            {"internalType": "string", "name": "identity", "type": "string"}
        ],
        "name": "submitAttestation",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]

def fetch_pqc_attestation():
    print("📡 [1/3] Fetching PQC-secured payload from FastAPI gateway...")
    payload_data = {
        "to": CONTRACT_ADDRESS,
        "action": "submitAttestation",
        "value": 0
    }
    response = requests.post(API_URL, json=payload_data)
    if response.status_code == 200:
        res_json = response.json()
        print("✅ PQC Attestation secured from gateway.")
        return res_json["payload"]
    else:
        raise Exception(f"Gateway error: {response.text}")

def submit_to_blockchain(payload):
    print("🔗 [2/3] Connecting to EVM provider...")
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    
    if not w3.is_connected():
        raise Exception(f"Could not connect to RPC endpoint: {RPC_URL}")

    account = w3.eth.account.from_key(PRIVATE_KEY)
    contract = w3.eth.contract(address=Web3.to_checksum_address(CONTRACT_ADDRESS), abi=CONTRACT_ABI)
    
    anchor_bytes = bytes.fromhex(payload['anchor_hash'])
    identity_str = payload['metadata'].get('architecture_identity', 'DARKGHOST-PQC-CORE')

    print(f"🚀 [3/3] Dynamic gas calculation & transaction dispatch from: {account.address}")
    
    # Fetch live network gas price and add a 25% buffer to prevent underpricing
    live_gas_price = w3.eth.gas_price
    buffered_gas_price = int(live_gas_price * 1.25)
    
    # Build transaction
    nonce = w3.eth.get_transaction_count(account.address)
    txn = contract.functions.submitAttestation(anchor_bytes, identity_str).build_transaction({
        'chainId': w3.eth.chain_id,
        'gas': 150000,
        'gasPrice': buffered_gas_price,
        'nonce': nonce,
    })

    # Sign transaction
    signed_txn = w3.eth.account.sign_transaction(txn, private_key=PRIVATE_KEY)
    
    # Send transaction
    tx_hash = w3.eth.send_raw_transaction(signed_txn.raw_transaction)
    print(f"✅ Transaction successfully dispatched! Hash: {w3.to_hex(tx_hash)}")

if __name__ == "__main__":
    try:
        attested_payload = fetch_pqc_attestation()
        submit_to_blockchain(attested_payload)
    except Exception as e:
        print(f"❌ [ERROR] {e}")
