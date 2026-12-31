# eu-kyb-check

Free, zero-dependency, MIT-licensed Python CLI for **offline EU & UK company/VAT checksum validation** — with optional one-flag live lookups and daily new-incorporations feeds powered by **[UK & EU Official Company Registry KYB API on Apify](https://apify.com/aditya.mulawarman/eu-uk-company-registry-kyb)**.

## What Works Offline (`$0`, No Token Required)

- **France** SIREN (9-digit Luhn) & SIRET (14-digit Luhn + official La Poste exception)
- **Norway** Brønnøysundregistrene `orgnr` (Mod-11, supports `NO...MVA`)
- **Czech Republic** ARES `IČO` (Mod-11)
- **ISO 17442 LEI** (MOD 97-10)
- **UK** Companies House CRN format
- **EU VAT** regex (all 27 EU member states + `XI`, `GR` → `EL`), plus France Mod-97 key, Czech IČO Mod-11, and post-Brexit `GB` rejection

## Install

```bash
pip install git+https://github.com/adityamulawarman/eu-kyb-check.git
```

## Quick Start

### 1. Offline Checksum Validation (`$0`, Instant)

```bash
eu-kyb-check 552081317 923609016 27082440 2138002P5RNKC5W2JZ46 FR40303265045
# [PASS] 552081317 -> kind=fr_siren country=FR
# [PASS] 923609016 -> kind=no_orgnr country=NO
# [PASS] 27082440 -> kind=cz_ico country=CZ
# [PASS] 2138002P5RNKC5W2JZ46 -> kind=lei country=-
# [PASS] FR40303265045 -> kind=eu_vat country=FR

eu-kyb-check 552081318 --country FR --json
```

### 2. Live Official Registry Lookup (`--lookup`)

Invalid identifiers are caught locally before any API call (`$0` charged):

```bash
export APIFY_TOKEN="your_apify_token"
eu-kyb-check --lookup 552081317 923609016 27082440 2138002P5RNKC5W2JZ46
```

### 3. Daily New Incorporations Feed (`--new-companies`)

```bash
eu-kyb-check --new-companies --countries NO FR CZ --days 7 --max-items 10
```

## Pricing & AI / MCP Access

- **Apify Store**: https://apify.com/aditya.mulawarman/eu-uk-company-registry-kyb (`$1.50 / 1K` Free & Bronze, `$1.35 / 1K` Silver, `$1.20 / 1K` Gold; invalid checksums / not found / errors / `{}` demo = **`$0`**; `$5` free monthly Apify credit ≈ **3,300 KYB records**).
- **Hosted MCP URL** (Claude, Cursor, Antigravity): `https://mcp.apify.com?tools=aditya.mulawarman/eu-uk-company-registry-kyb`

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest -v
```

## License

MIT © 2026 Aditya Mulawarman
