use anchor_lang::prelude::*;

use crate::{constants::*, state::*};

#[derive(Accounts)]
pub struct InitOrg<'info> {
    #[account(mut)]
    pub admin: Signer<'info>,
    #[account(init, payer = admin, space = 8 + Org::INIT_SPACE, seeds = [ORG_SEED, admin.key().as_ref()], bump)]
    pub org: Account<'info, Org>,
    pub system_program: Program<'info, System>,
}

pub fn handle_init_org(ctx: Context<InitOrg>, name_hash: [u8; 32]) -> Result<()> {
    let org = &mut ctx.accounts.org;
    org.admin = ctx.accounts.admin.key();
    org.name_hash = name_hash;
    org.bump = ctx.bumps.org;
    Ok(())
}

#[derive(Accounts)]
#[instruction(key: Pubkey)]
pub struct AddExpert<'info> {
    #[account(mut)]
    pub admin: Signer<'info>,
    #[account(mut, has_one = admin)]
    pub org: Account<'info, Org>,
    #[account(
        init,
        payer = admin,
        space = 8 + Expert::INIT_SPACE,
        seeds = [EXPERT_SEED, org.key().as_ref(), key.as_ref()],
        bump
    )]
    pub expert: Account<'info, Expert>,
    pub system_program: Program<'info, System>,
}

pub fn handle_add_expert(ctx: Context<AddExpert>, key: Pubkey, role: u8) -> Result<()> {
    let expert = &mut ctx.accounts.expert;
    expert.org = ctx.accounts.org.key();
    expert.key = key;
    expert.role = role;
    expert.active = true;
    expert.added_at = Clock::get()?.unix_timestamp;
    expert.bump = ctx.bumps.expert;
    ctx.accounts.org.experts += 1;
    Ok(())
}

#[derive(Accounts)]
pub struct RevokeExpert<'info> {
    pub admin: Signer<'info>,
    #[account(has_one = admin)]
    pub org: Account<'info, Org>,
    #[account(mut, has_one = org)]
    pub expert: Account<'info, Expert>,
}

/// Revoking keeps the account: past changes stay attributable, new ones are refused.
pub fn handle_revoke_expert(ctx: Context<RevokeExpert>) -> Result<()> {
    let expert = &mut ctx.accounts.expert;
    expert.active = false;
    expert.revoked_at = Clock::get()?.unix_timestamp;
    Ok(())
}

#[derive(Accounts)]
pub struct ReinstateExpert<'info> {
    pub admin: Signer<'info>,
    #[account(has_one = admin)]
    pub org: Account<'info, Org>,
    #[account(mut, has_one = org)]
    pub expert: Account<'info, Expert>,
}

/// Gives a revoked expert their authorization back (e.g. a contractor returns). `revoked_at` keeps the last revocation.
pub fn handle_reinstate_expert(ctx: Context<ReinstateExpert>) -> Result<()> {
    ctx.accounts.expert.active = true;
    Ok(())
}
