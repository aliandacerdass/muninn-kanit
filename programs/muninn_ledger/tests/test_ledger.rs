use {
    anchor_lang::{
        prelude::Pubkey, solana_program::instruction::Instruction, solana_program::system_program,
        AccountDeserialize, InstructionData, ToAccountMetas,
    },
    litesvm::LiteSVM,
    muninn_ledger::{
        state::{Expert, Org, RecordHead},
        ACTION_APPROVE, ACTION_CREATE, ACTION_EDIT, ACTION_ERASE, EXPERT_SEED, ORG_SEED, RECORD_SEED,
    },
    solana_keypair::Keypair,
    solana_message::{Message, VersionedMessage},
    solana_signer::Signer,
    solana_transaction::versioned::VersionedTransaction,
};

const EMPTY: [u8; 32] = [0u8; 32];

fn h(tag: u8) -> [u8; 32] {
    [tag; 32]
}

fn send(svm: &mut LiteSVM, ix: Instruction, signer: &Keypair) -> Result<(), String> {
    svm.expire_blockhash();
    let bh = svm.latest_blockhash();
    let msg = Message::new_with_blockhash(&[ix], Some(&signer.pubkey()), &bh);
    let tx = VersionedTransaction::try_new(VersionedMessage::Legacy(msg), &[signer]).unwrap();
    svm.send_transaction(tx)
        .map(|_| ())
        .map_err(|e| format!("{:?}\n{}", e.err, e.meta.logs.join("\n")))
}

fn pda(seeds: &[&[u8]]) -> Pubkey {
    Pubkey::find_program_address(seeds, &muninn_ledger::id()).0
}
fn org_pda(admin: &Pubkey) -> Pubkey {
    pda(&[ORG_SEED, admin.as_ref()])
}
fn expert_pda(org: &Pubkey, key: &Pubkey) -> Pubkey {
    pda(&[EXPERT_SEED, org.as_ref(), key.as_ref()])
}
fn record_pda(org: &Pubkey, id: &[u8; 32]) -> Pubkey {
    pda(&[RECORD_SEED, org.as_ref(), id])
}

fn read<T: AccountDeserialize>(svm: &LiteSVM, a: &Pubkey) -> T {
    T::try_deserialize(&mut svm.get_account(a).unwrap().data.as_slice()).unwrap()
}

struct World {
    svm: LiteSVM,
    admin: Keypair,
    org: Pubkey,
}

fn world() -> World {
    let mut svm = LiteSVM::new();
    let so = include_bytes!(concat!(env!("CARGO_TARGET_TMPDIR"), "/../deploy/muninn_ledger.so"));
    svm.add_program(muninn_ledger::id(), so).unwrap();
    let admin = Keypair::new();
    svm.airdrop(&admin.pubkey(), 10_000_000_000).unwrap();
    let org = org_pda(&admin.pubkey());
    let ix = Instruction::new_with_bytes(
        muninn_ledger::id(),
        &muninn_ledger::instruction::InitOrg { name_hash: h(7) }.data(),
        muninn_ledger::accounts::InitOrg { admin: admin.pubkey(), org, system_program: system_program::ID }
            .to_account_metas(None),
    );
    send(&mut svm, ix, &admin).expect("init org");
    World { svm, admin, org }
}

fn add_expert(w: &mut World, admin: &Keypair, key: Pubkey) -> Result<(), String> {
    let org = org_pda(&admin.pubkey());
    let ix = Instruction::new_with_bytes(
        muninn_ledger::id(),
        &muninn_ledger::instruction::AddExpert { key, role: 1 }.data(),
        muninn_ledger::accounts::AddExpert {
            admin: admin.pubkey(),
            org: w.org,
            expert: expert_pda(&org, &key),
            system_program: system_program::ID,
        }
        .to_account_metas(None),
    );
    send(&mut w.svm, ix, admin)
}

fn new_expert(w: &mut World) -> Keypair {
    let k = Keypair::new();
    w.svm.airdrop(&k.pubkey(), 1_000_000_000).unwrap();
    let admin = w.admin.insecure_clone();
    add_expert(w, &admin, k.pubkey()).expect("add expert");
    k
}

fn revoke(w: &mut World, key: &Pubkey) {
    let ix = Instruction::new_with_bytes(
        muninn_ledger::id(),
        &muninn_ledger::instruction::RevokeExpert {}.data(),
        muninn_ledger::accounts::RevokeExpert { admin: w.admin.pubkey(), org: w.org, expert: expert_pda(&w.org, key) }
            .to_account_metas(None),
    );
    let admin = w.admin.insecure_clone();
    send(&mut w.svm, ix, &admin).expect("revoke");
}

fn reinstate(w: &mut World, admin: &Keypair, key: &Pubkey) -> Result<(), String> {
    let ix = Instruction::new_with_bytes(
        muninn_ledger::id(),
        &muninn_ledger::instruction::ReinstateExpert {}.data(),
        muninn_ledger::accounts::ReinstateExpert { admin: admin.pubkey(), org: w.org, expert: expert_pda(&w.org, key) }
            .to_account_metas(None),
    );
    send(&mut w.svm, ix, admin)
}

fn change(w: &mut World, org: Pubkey, expert: &Keypair, id: [u8; 32], action: u8, prev: [u8; 32], new: [u8; 32]) -> Result<(), String> {
    let ix = Instruction::new_with_bytes(
        muninn_ledger::id(),
        &muninn_ledger::instruction::RecordChange { record_id: id, action, prev_hash: prev, new_hash: new }.data(),
        muninn_ledger::accounts::RecordChange {
            signer: expert.pubkey(),
            org,
            expert: expert_pda(&org, &expert.pubkey()),
            record: record_pda(&org, &id),
            system_program: system_program::ID,
        }
        .to_account_metas(None),
    );
    send(&mut w.svm, ix, expert)
}

#[test]
fn expert_signed_changes_build_a_versioned_history() {
    let mut w = world();
    let ayse = new_expert(&mut w);
    let mehmet = new_expert(&mut w);
    let org = w.org;
    let id = h(1);

    change(&mut w, org, &ayse, id, ACTION_CREATE, EMPTY, h(10)).expect("create");
    change(&mut w, org, &ayse, id, ACTION_EDIT, h(10), h(11)).expect("edit");
    change(&mut w, org, &mehmet, id, ACTION_APPROVE, h(11), h(12)).expect("approve");

    let rec: RecordHead = read(&w.svm, &record_pda(&org, &id));
    assert_eq!(rec.version, 3);
    assert_eq!(rec.head_hash, h(12));
    assert_eq!(rec.last_action, ACTION_APPROVE);
    assert_eq!(rec.last_expert, mehmet.pubkey());
    let o: Org = read(&w.svm, &org);
    assert_eq!((o.experts, o.records), (2, 1));
    let e: Expert = read(&w.svm, &expert_pda(&org, &ayse.pubkey()));
    assert_eq!(e.changes, 2);
}

#[test]
fn stale_prev_hash_is_rejected_so_history_cannot_fork() {
    let mut w = world();
    let ayse = new_expert(&mut w);
    let org = w.org;
    change(&mut w, org, &ayse, h(1), ACTION_CREATE, EMPTY, h(10)).expect("create");
    change(&mut w, org, &ayse, h(1), ACTION_EDIT, h(10), h(11)).expect("edit");
    // Someone tries to write on top of an older version (or a secretly changed DB).
    let err = change(&mut w, org, &ayse, h(1), ACTION_EDIT, h(10), h(99)).unwrap_err();
    assert!(err.contains("StaleHead"), "{err}");
}

#[test]
fn revoked_expert_cannot_record_but_past_changes_stay() {
    let mut w = world();
    let mehmet = new_expert(&mut w);
    let org = w.org;
    change(&mut w, org, &mehmet, h(1), ACTION_CREATE, EMPTY, h(10)).expect("create");
    revoke(&mut w, &mehmet.pubkey());
    let err = change(&mut w, org, &mehmet, h(1), ACTION_EDIT, h(10), h(11)).unwrap_err();
    assert!(err.contains("ExpertInactive"), "{err}");
    let rec: RecordHead = read(&w.svm, &record_pda(&org, &h(1)));
    assert_eq!(rec.last_expert, mehmet.pubkey());
}

#[test]
fn unregistered_key_cannot_record() {
    let mut w = world();
    let stranger = Keypair::new();
    w.svm.airdrop(&stranger.pubkey(), 1_000_000_000).unwrap();
    let org = w.org;
    let err = change(&mut w, org, &stranger, h(1), ACTION_CREATE, EMPTY, h(10)).unwrap_err();
    assert!(err.contains("AccountNotInitialized"), "{err}");
}

#[test]
fn only_admin_can_add_experts() {
    let mut w = world();
    let intruder = Keypair::new();
    w.svm.airdrop(&intruder.pubkey(), 1_000_000_000).unwrap();
    let org = w.org;
    let ix = Instruction::new_with_bytes(
        muninn_ledger::id(),
        &muninn_ledger::instruction::AddExpert { key: intruder.pubkey(), role: 1 }.data(),
        muninn_ledger::accounts::AddExpert {
            admin: intruder.pubkey(),
            org,
            expert: expert_pda(&org, &intruder.pubkey()),
            system_program: system_program::ID,
        }
        .to_account_metas(None),
    );
    let err = send(&mut w.svm, ix, &intruder).unwrap_err();
    assert!(err.contains("ConstraintHasOne"), "{err}");
}

#[test]
fn expert_of_another_org_cannot_write_here() {
    let mut a = world();
    let ayse = new_expert(&mut a);
    // A second company, with its own admin, in the same chain.
    let admin_b = Keypair::new();
    a.svm.airdrop(&admin_b.pubkey(), 10_000_000_000).unwrap();
    let org_b = org_pda(&admin_b.pubkey());
    let ix = Instruction::new_with_bytes(
        muninn_ledger::id(),
        &muninn_ledger::instruction::InitOrg { name_hash: h(8) }.data(),
        muninn_ledger::accounts::InitOrg { admin: admin_b.pubkey(), org: org_b, system_program: system_program::ID }
            .to_account_metas(None),
    );
    send(&mut a.svm, ix, &admin_b).expect("org b");
    let err = change(&mut a, org_b, &ayse, h(1), ACTION_CREATE, EMPTY, h(10)).unwrap_err();
    assert!(err.contains("AccountNotInitialized"), "{err}");
}

#[test]
fn first_change_must_be_create_and_create_only_once() {
    let mut w = world();
    let ayse = new_expert(&mut w);
    let org = w.org;
    let err = change(&mut w, org, &ayse, h(1), ACTION_EDIT, EMPTY, h(10)).unwrap_err();
    assert!(err.contains("FirstChangeMustBeCreate"), "{err}");
    change(&mut w, org, &ayse, h(1), ACTION_CREATE, EMPTY, h(10)).expect("create");
    let err = change(&mut w, org, &ayse, h(1), ACTION_CREATE, h(10), h(11)).unwrap_err();
    assert!(err.contains("AlreadyCreated"), "{err}");
}

#[test]
fn erased_record_is_frozen() {
    let mut w = world();
    let ayse = new_expert(&mut w);
    let org = w.org;
    change(&mut w, org, &ayse, h(1), ACTION_CREATE, EMPTY, h(10)).expect("create");
    change(&mut w, org, &ayse, h(1), ACTION_ERASE, h(10), EMPTY).expect("erase");
    let err = change(&mut w, org, &ayse, h(1), ACTION_EDIT, EMPTY, h(11)).unwrap_err();
    assert!(err.contains("RecordErased"), "{err}");
}

#[test]
fn erase_must_clear_the_fingerprint() {
    let mut w = world();
    let ayse = new_expert(&mut w);
    let org = w.org;
    change(&mut w, org, &ayse, h(1), ACTION_CREATE, EMPTY, h(10)).expect("create");
    let err = change(&mut w, org, &ayse, h(1), ACTION_ERASE, h(10), h(11)).unwrap_err();
    assert!(err.contains("EraseMustClearFingerprint"), "{err}");
}

#[test]
fn unknown_action_is_rejected() {
    let mut w = world();
    let ayse = new_expert(&mut w);
    let org = w.org;
    let err = change(&mut w, org, &ayse, h(1), 42, EMPTY, h(10)).unwrap_err();
    assert!(err.contains("InvalidAction"), "{err}");
}

#[test]
fn admin_can_reinstate_a_revoked_expert_and_only_the_admin() {
    let mut w = world();
    let can = new_expert(&mut w);
    let org = w.org;
    change(&mut w, org, &can, h(1), ACTION_CREATE, EMPTY, h(10)).expect("create");
    revoke(&mut w, &can.pubkey());
    let err = change(&mut w, org, &can, h(1), ACTION_EDIT, h(10), h(11)).unwrap_err();
    assert!(err.contains("ExpertInactive"), "{err}");
    // someone who is not the admin cannot give the authorization back
    let intruder = Keypair::new();
    w.svm.airdrop(&intruder.pubkey(), 1_000_000_000).unwrap();
    let err = reinstate(&mut w, &intruder, &can.pubkey()).unwrap_err();
    assert!(err.contains("ConstraintHasOne"), "{err}");
    let admin = w.admin.insecure_clone();
    reinstate(&mut w, &admin, &can.pubkey()).expect("reinstate");
    change(&mut w, org, &can, h(1), ACTION_EDIT, h(10), h(11)).expect("writes again");
    let e: Expert = read(&w.svm, &expert_pda(&org, &can.pubkey()));
    assert!(e.active && e.changes == 2);
}
