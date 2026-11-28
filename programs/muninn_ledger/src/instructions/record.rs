use anchor_lang::prelude::*;

use crate::{constants::*, error::LedgerError, state::*};

#[derive(Accounts)]
#[instruction(record_id: [u8; 32])]
pub struct RecordChange<'info> {
    /// The expert's own device key: the transaction signature is the proof of "who".
    #[account(mut)]
    pub signer: Signer<'info>,
    #[account(mut)]
    pub org: Account<'info, Org>,
    #[account(
        mut,
        seeds = [EXPERT_SEED, org.key().as_ref(), signer.key().as_ref()],
        bump = expert.bump,
        constraint = expert.active @ LedgerError::ExpertInactive,
    )]
    pub expert: Account<'info, Expert>,
    #[account(
        init_if_needed,
        payer = signer,
        space = 8 + RecordHead::INIT_SPACE,
        seeds = [RECORD_SEED, org.key().as_ref(), &record_id],
        bump
    )]
    pub record: Account<'info, RecordHead>,
    pub system_program: Program<'info, System>,
}

pub fn handle_record_change(
    ctx: Context<RecordChange>,
    record_id: [u8; 32],
    action: u8,
    prev_hash: [u8; 32],
    new_hash: [u8; 32],
) -> Result<()> {
    require!(action <= ACTION_ERASE, LedgerError::InvalidAction);
    require!(action != ACTION_ERASE || new_hash == [0u8; 32], LedgerError::EraseMustClearFingerprint);
    let now = Clock::get()?.unix_timestamp;
    let org_key = ctx.accounts.org.key();
    let record = &mut ctx.accounts.record;

    if record.version == 0 {
        require!(action == ACTION_CREATE && prev_hash == [0u8; 32], LedgerError::FirstChangeMustBeCreate);
        record.org = org_key;
        record.record_id = record_id;
        record.created_at = now;
        record.bump = ctx.bumps.record;
        ctx.accounts.org.records += 1;
    } else {
        require!(action != ACTION_CREATE, LedgerError::AlreadyCreated);
        require!(record.last_action != ACTION_ERASE, LedgerError::RecordErased);
        require!(prev_hash == record.head_hash, LedgerError::StaleHead);
    }

    record.version += 1;
    record.head_hash = new_hash;
    record.last_action = action;
    record.last_expert = ctx.accounts.signer.key();
    record.updated_at = now;
    ctx.accounts.expert.changes += 1;

    emit!(ChangeRecorded {
        org: org_key,
        record_id,
        version: record.version,
        action,
        prev_hash,
        new_hash,
        expert: ctx.accounts.signer.key(),
        ts: now,
    });
    Ok(())
}
