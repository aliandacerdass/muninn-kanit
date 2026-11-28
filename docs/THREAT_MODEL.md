# Threat model

| Attacker wants to | Result | Why |
|---|---|---|
| Edit the database silently (IT admin, intruder) | The record shows as tampered and cannot be extended (`StaleHead`). | The local fingerprint no longer matches the chain. |
| Rewrite history | Not possible. | Events live in Solana transaction logs; the program increments the version. |
| Make a change in another expert's name | Rejected. | The change is signed with the expert's own key, which in production stays on their device (the local demo holds all demo keys on one server). |
| Write with a key the organization never registered | Rejected. | The `Expert` account is derived from `["expert", org, key]`; without it the transaction fails. |
| Write with an expert of another organization | Rejected. | The expert account is bound to the organization's address. |
| Write with a revoked expert | Rejected (`ExpertInactive`). | The admin closes the authorization with `revoke_expert`; only the admin can give it back with `reinstate_expert`. |
| Add an expert without being admin | Rejected. | `Org.admin` must sign. |
| Read content from the chain | Not possible. | Only salted fingerprints are on-chain; salts stay on the device. |
| Bring back an erased record | Not possible. | Content and salt are deleted; the record is frozen on-chain (`RecordErased`). |

## Out of scope (honest limits)

- **Key theft:** if an expert's device is compromised, the thief can sign as that expert until the admin revokes the key. Past signatures stay visible, and their timestamps show which ones came after the theft.
- **Admin key:** a malicious admin could add a fake expert, but that addition is also on-chain with its time. The admin could later be a multisig account (e.g. Squads).
- **Correctness of content:** the chain cannot know that a value is wrong. It proves who signed it and when.
- **Bypassing the app entirely:** a record inserted directly into the database shows as "not on-chain", which is itself an alarm.
