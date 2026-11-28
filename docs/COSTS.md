# Costs

Source: `getMinimumBalanceForRentExemption` on 28 November 2026 (devnet and mainnet return the same value, 5,080 lamports per byte). 1 SOL = 1,000,000,000 lamports.

Reproduce:

```bash
curl -s https://api.devnet.solana.com -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"getMinimumBalanceForRentExemption","params":[162]}'
# {"jsonrpc":"2.0","result":1473200,"id":1}
```

| Item | Size | When | Cost |
|---|---|---|---|
| Transaction fee (1 signature) | | every change | 5,000 lamports = 0.000005 SOL |
| `Org` account | 85 bytes | once per organization | 1,082,040 lamports ≈ 0.0011 SOL |
| `Expert` account | 99 bytes | once per expert | 1,153,160 lamports ≈ 0.0012 SOL |
| `RecordHead` account | 162 bytes | once per record | 1,473,200 lamports ≈ 0.0015 SOL |
| Change history (`ChangeRecorded` event) | transaction log | every change | no extra rent |

Rent is a deposit held by the account. This version has no instruction that closes accounts, so the deposit stays locked.

## Example: a mid-size plant, one year

50 experts, 10,000 memory records, 200,000 changes per year (about 550 per day):

| Item | Calculation | SOL |
|---|---|---|
| Organization | 1 × 0.0011 | 0.0011 |
| Experts | 50 × 0.0012 | 0.058 |
| Records (one-time deposit) | 10,000 × 0.0015 | 14.7 |
| Changes (per year) | 200,000 × 0.000005 | 1.0 |

The proof of one change costs 0.000005 SOL. One million changes a year is 5 SOL in fees.

## Scaling further

The largest item is the per-record deposit. That account is what lets the program itself enforce "a change must quote the current fingerprint". For very large organizations there are two options:

- **Batch anchoring:** seal the Merkle root of many changes in one transaction. No per-record account is needed, but continuity is then checked by the verifier, not by the program.
- **Compressed accounts:** keep record heads in a Merkle tree, bringing the deposit close to zero.
