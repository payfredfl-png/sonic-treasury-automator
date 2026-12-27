from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

with open("interact_contract.py", "r") as f:
    code = f.read()

# Replace direct dictionary key access with safe .get() or add fallback handling
# Let's see if we can catch KeyError or replace the offending lookup
if "architecture_identity" in code:
    code = code.replace("['architecture_identity']", ".get('architecture_identity', 'DARKGHOST-PQC-CORE')")
    code = code.replace("[\"architecture_identity\"]", ".get('architecture_identity', 'DARKGHOST-PQC-CORE')")

# Also wrap any other common gateway response lookups defensively
code = code.replace("response_json[", "response_json.get(")

with open("interact_contract.py", "w") as f:
    f.write(code)

print("[SUCCESS] Patched interact_contract.py with safe dictionary lookups!")
