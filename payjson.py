#!/usr/bin/env python3
"""POST JSON to an x402 endpoint, pay accepts[0] with EIP-3009, print the result.
Usage: payjson.py <url> '<json body>'   (key from .wallet/buyer.json, or $PK)"""
import base64, json, os, secrets, sys, time
import requests
from eth_account import Account
from eth_account.messages import encode_typed_data

url, raw = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "{}")
PK = os.environ.get("PK") or json.load(open("/home/dgx_spark/x402/.wallet/buyer.json"))["privateKey"]
acct = Account.from_key(PK)
s = requests.Session()

r = s.post(url, data=raw.encode(), headers={"content-type": "application/json"}, timeout=120)
print("probe", r.status_code, r.text[:200])
if r.status_code != 402:
    sys.exit(0)
acc = (json.loads(base64.b64decode(r.headers.get("payment-required") or r.headers.get("PAYMENT-REQUIRED")))["accepts"][0]
       if (r.headers.get("payment-required") or r.headers.get("PAYMENT-REQUIRED"))
       else r.json()["accepts"][0])
now = int(time.time())
auth = {"from": acct.address, "to": acc["payTo"], "value": str(int(acc.get("amount") or acc["maxAmountRequired"])),
        "validAfter": str(now - 600), "validBefore": str(now + min(int(acc.get("maxTimeoutSeconds") or 600), 600)),
        "nonce": "0x" + secrets.token_hex(32)}
extra = acc.get("extra") or {}
msg = encode_typed_data(full_message={
    "types": {"EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                               {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}],
              "TransferWithAuthorization": [{"name": "from", "type": "address"}, {"name": "to", "type": "address"},
                                            {"name": "value", "type": "uint256"}, {"name": "validAfter", "type": "uint256"},
                                            {"name": "validBefore", "type": "uint256"}, {"name": "nonce", "type": "bytes32"}]},
    "primaryType": "TransferWithAuthorization",
    "domain": {"name": extra.get("name", "USD Coin"), "version": extra.get("version", "2"), "chainId": 8453,
               "verifyingContract": acc["asset"]},
    "message": {"from": auth["from"], "to": auth["to"], "value": int(auth["value"]), "validAfter": int(auth["validAfter"]),
                "validBefore": int(auth["validBefore"]), "nonce": auth["nonce"]}})
sig = acct.sign_message(msg).signature.hex()
sig = sig if sig.startswith("0x") else "0x" + sig
payload = {"x402Version": 2, "scheme": acc.get("scheme", "exact"), "network": acc["network"], "accepted": acc,
           "payload": {"signature": sig, "authorization": auth}}
hdr = base64.b64encode(json.dumps(payload).encode()).decode()

r2 = s.post(url, data=raw.encode(), headers={"content-type": "application/json", "PAYMENT-SIGNATURE": hdr}, timeout=240)
print("paid", r2.status_code, "tx=", r2.headers.get("x-tx", "-"))
print(r2.text[:1500])
