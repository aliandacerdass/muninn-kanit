use anchor_lang::prelude::*;

#[constant]
pub const ORG_SEED: &[u8] = b"org";
#[constant]
pub const EXPERT_SEED: &[u8] = b"expert";
#[constant]
pub const RECORD_SEED: &[u8] = b"record";

/// Change actions, mirroring what a Muninn expert can do to a memory record.
pub const ACTION_CREATE: u8 = 0;
pub const ACTION_EDIT: u8 = 1;
pub const ACTION_APPROVE: u8 = 2;
pub const ACTION_REJECT: u8 = 3;
pub const ACTION_MOVE: u8 = 4;
/// KVKK/GDPR erasure: content and salt are deleted off-chain; the record is frozen on-chain.
pub const ACTION_ERASE: u8 = 5;
