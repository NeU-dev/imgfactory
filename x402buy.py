#!/usr/bin/env python3
"""imgfactory buyer — one file, no SDK.

    pip install eth-account requests
    export PK=0x<private key>          # any EOA holding a little USDC on Base
    python3 x402buy.py resize/w512 in.jpg out.png
    python3 x402buy.py "nsfw/mosaic-auto" in.jpg out.jpg --param lvl=18

Flow: POST → 402 → sign accepts[0] as EIP-3009 TransferWithAuthorization →
resend the same body with PAYMENT-SIGNATURE → write the bytes. The facilitator
submits the transfer, so the buyer needs no ETH. If the call fails you are not
charged (unsettled authorization) or refunded from prepaid credit.
"""
import base64, json, os, secrets, sys, time

import requests
from eth_account import Account
from eth_account.messages import encode_typed_data

BASE = os.environ.get("BASE", "https://imgfactory.dartmate.workers.dev").rstrip("/")
RPC = os.environ.get("RPC", "https://base-rpc.publicnode.com")
PK = os.environ.get("PK") or os.environ.get("PRIVATE_KEY")


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def usdc_balance(addr, asset):
    """fail open: if the RPC is unreachable return a huge number and let the server decide."""
    try:
        r = requests.post(RPC, timeout=15, json={"jsonrpc": "2.0", "id": 1, "method": "eth_call",
            "params": [{"to": asset, "data": "0x70a08231" + "0" * 24 + addr[2:].lower()}, "latest"]})
        return int(r.json()["result"], 16)
    except Exception:
        return 10 ** 30


def main(argv):
    argv = list(argv)
    for i, a in enumerate(argv):
        if a in ("--base", "-b") and i + 1 < len(argv):
            globals()["BASE"] = argv[i + 1].rstrip("/")
            del argv[i:i + 2]
            break
    if len(argv) < 3:
        die(__doc__)
    op, src, dst = argv[0].lstrip("/"), argv[1], argv[2]
    if op.startswith("v1/"):
        op = op[3:]
    params = {}
    rest = argv[3:]
    while rest:
        k = rest.pop(0)
        if k in ("--base", "-b") and rest:
            globals()["BASE"] = rest.pop(0).rstrip("/")
        elif k == "--param" and rest:
            kk, _, vv = rest.pop(0).partition("=")
            params[kk] = vv
        else:
            die(f"unknown argument {k}")
    if not PK:
        die("no PK/PRIVATE_KEY set — any EOA works; fund it with a few USDC on Base")
    acct = Account.from_key(PK)
    body = open(src, "rb").read()
    url = op if op.startswith("http") else f"{BASE}/v1/{op}"
    files = {"file": (os.path.basename(src), body, "application/octet-stream")}
    s = requests.Session()

    r = s.post(url, params=params, files=files, timeout=60)
    print(f"probe {r.status_code}")
    if r.status_code != 402:
        open(dst, "wb").write(r.content)
        print(f"no payment needed → {dst} ({len(r.content)} bytes)")
        return 0

    ch = r.json()
    try:
        acc = ch["accepts"][0]
    except (KeyError, IndexError):
        die("402 had no accepts[0]:\n" + json.dumps(ch, indent=2)[:1500])
    now = int(time.time())
    amount = int(acc.get("amount") or acc.get("maxAmountRequired"))
    bal = usdc_balance(acct.address, acc["asset"])
    if bal < amount:
        die(f"insufficient USDC: {acct.address} holds {bal/1e6:.6f}, this call costs {amount/1e6:.4f}."
            f"\n  send USDC (Base) to that address, or use another PK.")
    auth = {
        "from": acct.address,
        "to": acc["payTo"],
        "value": str(acc.get("amount") or acc.get("maxAmountRequired")),
        "validAfter": str(now - 600),
        "validBefore": str(now + min(int(acc.get("maxTimeoutSeconds") or 600), 600)),
        "nonce": "0x" + secrets.token_hex(32),
    }
    extra = acc.get("extra") or {}
    signable = encode_typed_data(full_message={
        "types": {
            "EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                             {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}],
            "TransferWithAuthorization": [
                {"name": "from", "type": "address"}, {"name": "to", "type": "address"},
                {"name": "value", "type": "uint256"}, {"name": "validAfter", "type": "uint256"},
                {"name": "validBefore", "type": "uint256"}, {"name": "nonce", "type": "bytes32"}]},
        "primaryType": "TransferWithAuthorization",
        "domain": {"name": extra.get("name", "USD Coin"), "version": extra.get("version", "2"),
                   "chainId": 8453, "verifyingContract": acc["asset"]},
        "message": {"from": auth["from"], "to": auth["to"], "value": int(auth["value"]),
                    "validAfter": int(auth["validAfter"]), "validBefore": int(auth["validBefore"]),
                    "nonce": auth["nonce"]},
    })
    auth["value"] = str(auth["value"])
    sig = acct.sign_message(signable).signature.hex()
    if not sig.startswith("0x"):
        sig = "0x" + sig
    payload = {"x402Version": 2, "scheme": acc.get("scheme", "exact"), "network": acc["network"],
               "accepted": acc, "payload": {"signature": sig, "authorization": auth}}
    hdr = base64.b64encode(json.dumps(payload).encode()).decode()

    r2 = s.post(url, params=params, files=files, headers={"PAYMENT-SIGNATURE": hdr}, timeout=120)
    print(f"paid {r2.status_code} tx={r2.headers.get('x-tx', '-')}")
    if r2.status_code != 200:
        die("failed (not settled): " + r2.text[:1200])
    open(dst, "wb").write(r2.content)
    print(f"wrote {dst} ({len(r2.content)} bytes, {r2.headers.get('content-type')})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
