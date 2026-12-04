# imgfactory — image operations for AI agents (x402, USDC on Base)

Deterministic image processing as a paid HTTP/MCP API. No account, no API key: an unpaid call answers
HTTP 402 with the price, you sign an EIP-3009 authorization, resend the same body, and only a 200 is charged.

- Base URL: `https://imgfactory.dartmate.workers.dev`
- Catalog: [`/v1/ops`](https://imgfactory.dartmate.workers.dev/v1/ops) · manifest `/.well-known/agent.json` · MCP `/mcp`
- Prices $0.004–$0.10 per call, USDC on Base (`eip155:8453`). A failed paid call is refunded.

## What it does well

- **NSFW / adult-safe** — no moderation, files are not stored. Face-anchored automatic mosaic with no
  coordinates typed (`mosaic-auto`, local YuNet ONNX), box/band/blur censor, cover bars, doujin cover and page sizing.
- **Analysis (JSON)** — dimensions, EXIF, pHash (aHash 16×16), mono ratio, face boxes, NSFW score, QR decode.
- **Conversion / resize / thumbnails / OGP / PDF** — 92 operations, disjoint, including batch jobs up to 100 files.

## Try it without a file

If no usable body is sent (plain GET, empty body, or JSON without `url`/`base64`), the call runs on a bundled
sample image and answers with `X-Input: sample`. Useful for a first look; send your own bytes for real output.

```bash
curl -s https://imgfactory.dartmate.workers.dev/v1/analyze/dimensions   # 402
# sign accepts[0], resend the same request with PAYMENT-SIGNATURE → 200 JSON
```

## Pay in one command

```bash
curl -O https://imgfactory.dartmate.workers.dev/static/x402buy.py   # ~110 lines, python3 + eth-account + requests
PK=0x… python3 x402buy.py nsfw/mosaic-auto in.jpg out.jpg           # prints X-TX on success
PK=0x… python3 x402buy.py analyze/exif in.jpg out.json
```

## MCP

```bash
claude mcp add --transport http imgfactory https://imgfactory.dartmate.workers.dev/mcp -H "X-WALLET: <your 0x address>"
```

`X-WALLET` is optional; it only enables prepaid-credit calls.

## Free lane

- `GET /v1/credits/trial?wallet=<0x>` — 0.35 USDC of real credit, once per wallet, no signature.
- `GET /v1/convert/to-png` — one free call per IP per 24 h (header `X-TRIAL: 1`).

## Client script

`x402buy.py` in this repo is the same file the API serves: it fetches the 402, signs EIP-3009, resends and
writes the bytes. `payjson.py` does the same for JSON bodies.

## Verified by third parties

- Settled (paid by its scout, receipt public): <https://settled.tools/s/0xc33408e28563274955c4dae91483d78f8fcb3f2e>
- Listed on CDP Bazaar, x402scan, x402station, agent402.

## Support

Refunds, incidents, questions: akina.ykst@gmail.com — live state at `/status`.

License: MIT.
