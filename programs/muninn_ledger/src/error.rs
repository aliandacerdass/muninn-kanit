use anchor_lang::prelude::*;

#[error_code]
pub enum LedgerError {
    #[msg("Expert is not active in this organization")]
    ExpertInactive,
    #[msg("Unknown action")]
    InvalidAction,
    #[msg("prev_hash does not match the record's current fingerprint")]
    StaleHead,
    #[msg("The first change of a record must be a create with an empty prev_hash")]
    FirstChangeMustBeCreate,
    #[msg("A record cannot be created twice")]
    AlreadyCreated,
    #[msg("Record was erased (KVKK) and is frozen")]
    RecordErased,
    #[msg("An erase must set the fingerprint to zero")]
    EraseMustClearFingerprint,
}
