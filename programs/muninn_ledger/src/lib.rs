pub mod constants;
pub mod error;
pub mod instructions;
pub mod state;

use anchor_lang::prelude::*;

pub use constants::*;
pub use instructions::*;
pub use state::*;

declare_id!("HCRdCRKZBpKG6h47w4UTAaj6hZEJtVtm4q3kbNaA6qo5");

/// Muninn Proof: who changed which memory record, what changed (as a salted fingerprint)
/// and when, signed by the expert's own key. Content never leaves the company.
#[program]
pub mod muninn_ledger {
    use super::*;

    pub fn init_org(ctx: Context<InitOrg>, name_hash: [u8; 32]) -> Result<()> {
        crate::instructions::org::handle_init_org(ctx, name_hash)
    }

    pub fn add_expert(ctx: Context<AddExpert>, key: Pubkey, role: u8) -> Result<()> {
        crate::instructions::org::handle_add_expert(ctx, key, role)
    }

    pub fn revoke_expert(ctx: Context<RevokeExpert>) -> Result<()> {
        crate::instructions::org::handle_revoke_expert(ctx)
    }

    pub fn reinstate_expert(ctx: Context<ReinstateExpert>) -> Result<()> {
        crate::instructions::org::handle_reinstate_expert(ctx)
    }

    pub fn record_change(
        ctx: Context<RecordChange>,
        record_id: [u8; 32],
        action: u8,
        prev_hash: [u8; 32],
        new_hash: [u8; 32],
    ) -> Result<()> {
        crate::instructions::record::handle_record_change(ctx, record_id, action, prev_hash, new_hash)
    }
}
