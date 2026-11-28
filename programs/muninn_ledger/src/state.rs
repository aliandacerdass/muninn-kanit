use anchor_lang::prelude::*;

/// A company using Muninn. The admin decides whose signatures count.
#[account]
#[derive(InitSpace)]
pub struct Org {
    pub admin: Pubkey,
    /// sha256 of the organization name: the name itself stays off-chain.
    pub name_hash: [u8; 32],
    pub experts: u32,
    pub records: u64,
    pub bump: u8,
}

/// Binds an expert's device key to the organization: this is the "who".
#[account]
#[derive(InitSpace)]
pub struct Expert {
    pub org: Pubkey,
    pub key: Pubkey,
    pub role: u8,
    pub active: bool,
    pub added_at: i64,
    pub revoked_at: i64,
    pub changes: u64,
    pub bump: u8,
}

/// Latest state of one memory record. Content never comes on-chain: only a salted
/// fingerprint. Every change must quote the current fingerprint, so history cannot fork.
#[account]
#[derive(InitSpace)]
pub struct RecordHead {
    pub org: Pubkey,
    /// sha256 of the Muninn record id: the raw id stays off-chain.
    pub record_id: [u8; 32],
    pub version: u64,
    pub head_hash: [u8; 32],
    pub last_action: u8,
    pub last_expert: Pubkey,
    pub created_at: i64,
    pub updated_at: i64,
    pub bump: u8,
}

/// One entry of the audit trail. Lives in the transaction log: no rent, permanent, signed.
#[event]
pub struct ChangeRecorded {
    pub org: Pubkey,
    pub record_id: [u8; 32],
    pub version: u64,
    pub action: u8,
    pub prev_hash: [u8; 32],
    pub new_hash: [u8; 32],
    pub expert: Pubkey,
    pub ts: i64,
}
