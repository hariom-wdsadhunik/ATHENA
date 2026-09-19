# ADR-0002: Offsite Secondary Backup Replication Architecture and Multi-Tier Storage Invariants

**Status:** Accepted  
**Date:** 2026-09-17  
**Scope:** Infrastructure / Disaster Recovery / Storage Security (ENG-31)  
**Supersedes/Clarifies:** TASK-11 Architectural Design Report  

---

## 1. Context

ATHENA's primary backup system (`scripts/backup_athena.ps1`, DEPLOY-02.4) creates byte-preserving, SHA-256-verified snapshots under `D:\Athena_Backups\`. While this protects against accidental file deletion, corrupted campaign ledgers, and software regressions, both the live repository (`D:\Athena`) and backup storage (`D:\Athena_Backups`) reside on the same physical D: drive volume. 

A physical hardware controller crash, bad sectors, or drive loss on the D: drive would destroy both authoritative research data and all local backup snapshots simultaneously. 

Technical debt item `ENG-31` mandates an automated secondary replication mechanism to mirror verified snapshots onto physically independent offsite secondary storage (such as external USB 3.2 Gen 2 NVMe drives or future network-attached storage).

---

## 2. Decision

We establish an independent, decoupled secondary replication engine (`scripts/replicate_athena_backup.ps1`) integrated with `scripts/backup_athena.ps1` and `scripts/restore_athena.ps1`, governed by the following architectural invariants:

### A. Strict Primary / Secondary Decoupling
- Secondary replication triggers **only** after primary backup has completed, passed SHA-256 verification, and been atomically published (`PRIMARY_BACKUP_VERIFIED`).
- Secondary replication **never** runs against `.staging` or incomplete snapshots.
- A failure during secondary replication (e.g. secondary disk full, unplugged USB, hash mismatch) **never** invalidates, deletes, or rolls back the valid primary backup snapshot. The primary backup remains 100% valid and verified.

### B. Two-Phase Staging & Direct SHA-256 Verification
- All transfers stage into `<SecondaryTarget>\.staging\<backup_id>\`.
- The engine executes a mandatory `FULL_SHA256` integrity check directly reading archive bytes from the secondary storage media. We explicitly reject weaker `MANIFEST_ONLY` verification modes.
- On successful verification, the staged directory is atomically promoted (`Move-Item`) to `<SecondaryTarget>\snapshots\<backup_id>\`.
- Only after successful promotion is the `.replication_complete` marker file written.
- Restore operations stage archive extraction into an isolated temporary directory (`.restore_staging_<guid>`), verify file inventory SHA-256 hashes, and promote to the final destination only upon 100% verification, preventing partial destination overwrites on failure.

### C. Publication Invariant
A secondary snapshot is considered **VALID** and eligible for retention or restoration if and only if:
1. `manifest.json` exists, is well-formed JSON, and contains `verification_status == "VALIDATED"`.
2. `.replication_complete` marker exists in the snapshot root directory.
3. Every archive in `archive_inventory` exists in `archives/` with non-zero byte length.
4. Physical SHA-256 checksums read directly from secondary media match `manifest.json`.
5. The `manifest_sha256` in `.replication_complete` exactly matches the physical manifest.

### D. Comprehensive 12-State Lifecycle Model
To resolve the design inconsistency between "eight operational states" in text and nine in diagrams in earlier drafts, we ratify the complete 12-state FSM:
1. `PRIMARY_BACKUP_IN_PROGRESS`
2. `PRIMARY_BACKUP_FAILED`
3. `PRIMARY_BACKUP_VERIFIED`
4. `SECONDARY_DISABLED`
5. `SECONDARY_UNAVAILABLE`
6. `SECONDARY_REPLICATION_IN_PROGRESS`
7. `SECONDARY_REPLICATION_FAILED`
8. `SECONDARY_VERIFYING`
9. `SECONDARY_VERIFICATION_FAILED`
10. `SECONDARY_VERIFIED`
11. `SECONDARY_CURRENT`
12. `SECONDARY_STALE`

### E. Concurrency Mutex Protection
- System concurrency is guarded across all backup and replication processes using the named global mutex `Global\ATHENA_BACKUP_ENGINE_MUTEX`.
- Wait timeout is strictly bounded to 5000 milliseconds (5 seconds).
- In the event of contention, the engine emits structured JSON event `concurrency_lock_failed` and exits with **code 2** without modifying storage.
- If a prior process died holding the lock, `AbandonedMutexException` is handled safely.

### F. Retention & Last-Known-Good Invariant
- Default retention quota is 3 valid secondary snapshots (`SECONDARY_RETENTION_COUNT = 3`).
- Only snapshots meeting the full publication invariant count toward the quota.
- Retention **never** prunes the last remaining valid snapshot (quota $\le 1$ guard).
- Retention **never** prunes the newest generation snapshot.

### G. Physical vs. Geographic Disaster Recovery Clarification
- External USB/NVMe media provides **physically independent media protection** when separated from the primary host.
- An attached USB drive does not guard against site-wide disasters. True geographic disaster recovery requires physical transport or replication to an offsite location.

---

## 3. Alternatives Considered

1. **Synchronous Multi-Destination Staging**:
   - *Description*: Stage archives simultaneously to both `D:\Athena_Backups` and `E:\Athena_Backups` during primary backup execution.
   - *Why Rejected*: Violates decoupling. An external USB drive write timeout or disconnect would abort the primary backup, failing local recovery protection.

2. **`MANIFEST_ONLY` Fast Verification Mode**:
   - *Description*: Verify only manifest existence and file sizes on secondary storage, trusting OS file copy caches.
   - *Why Rejected*: High risk of silent bit rot, partial buffer flushes, or USB disconnect truncation. Direct SHA-256 streaming verification from secondary storage is non-negotiable for institutional quantitative research.

3. **In-Place Snapshot Copying directly to `snapshots/<backup_id>`**:
   - *Description*: Copy files directly into the target snapshots folder without a `.staging` isolation directory.
   - *Why Rejected*: A power cut or USB disconnect during transfer would leave a partial snapshot that could be mistaken for a valid backup during disaster recovery.

4. **Hard-Coding Drive Letter `E:\`**:
   - *Description*: Enforcing `E:\` as the mandatory USB backup target.
   - *Why Rejected*: Windows dynamically assigns drive letters based on connected devices. Abstracting secondary storage as an arbitrary absolute path ensures support for any drive letter, UNC network path, or test fixture.

---

## 4. Trade-Offs Accepted

1. **Replication Latency**:
   - Performing full SHA-256 verification directly from secondary storage reads all transferred bytes a second time across the USB/storage bus. For ~500 MB backups, this adds 2–4 seconds of verification time. This trade-off is accepted unconditionally because cryptographic integrity guarantees far outweigh 4 seconds of replication latency.

2. **Disk Space on Secondary**:
   - Staging in `<SecondaryTarget>\.staging\<backup_id>` before atomic promotion requires temporarily having $2\times$ snapshot storage during transfer. This is safeguarded by the 5.0 GB minimum free space threshold (`-SecondaryMinFreeSpaceGB 5.0`).

---

## 5. References & Verification

- `scripts/replicate_athena_backup.ps1`
- `scripts/backup_athena.ps1`
- `scripts/restore_athena.ps1`
- `tests/unit/test_backup_secondary.py` (TEST-01 to TEST-17, 100% green)
- `docs/BACKUP_RECOVERY.md`
- `TECHNICAL_DEBT.md` (ENG-31 Closed)
