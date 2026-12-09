# HDM Companion Remote Pairing Implementation Plan

> **For agentic workers** Use superpowers:executing-plans to implement this plan task by task. Steps use checkboxes.

**Goal** Pair and verify an iPhone with ZJ over cellular data without a VPN.

**Architecture** A standalone loopback Node HTTP listener serves three operations on a pairing resource. A shared SQLite store supports the listener and a local operator CLI. A reverse proxy terminates trusted HTTPS. The SwiftUI app uses a Keychain-backed connection.

**Tech stack** Node 22.13 or later for SQLite, SwiftUI and URLSession on iOS 17 or later, an HTTPS reverse proxy, and GitHub Actions.

**Spec** [Remote pairing design](../specs/2026-12-08-companion-remote-pairing-design.md)

## Constraints

Only the Companion API is forwarded. The dashboard, inventory, and simulation stay local. The scope covers enrollment, verification, and revocation. Private deployment addresses and credentials live outside Git.

## Review focus

- Simultaneous attempts with one code must create one pairing.
- Invalid authentication and browser cross-origin requests must never return pairing data.
- A locally revoked device must stay revoked after service restart.
- Client-side networking errors must leave an existing pairing available for retry.
- HTTP addresses and redirects must not carry a pairing code or credential.

## Task 1 — Companion backend

- [ ] In `test/companion.test.mjs`, test concurrent redemption, expired and invalid codes, limited routes, bearer authorization, and persisted CLI-style revocation.
- [ ] Run `node --test test/companion.test.mjs` and confirm the missing module failure.
- [ ] In `companion.mjs`, implement `openPairingStore(path, {now}?)`, `createCompanionServer(store)`, and the local `serve`, `code`, `list`, and `revoke` commands. Use a transactional exchange, fifteen-minute single-use code, and hashed device credentials. Bind the listener to `127.0.0.1:8787`.
- [ ] Use `POST /v1/pairing` with `{code}` to create a pairing and return `{id,label,pairedAt,token}`. Use authenticated `GET /v1/pairing` for `{id,label,pairedAt}` and `DELETE /v1/pairing` for revocation. Use status 401 for invalid credentials and status 404 for other routes.
- [ ] Verify `npm.cmd test` and exercise the CLI against a temporary store.

## Task 2 — Companion iPhone connection

- [ ] Add a SwiftUI pairing section for the HTTPS origin and code. Use a session that rejects redirects and Keychain storage scoped to the current device. Support manual status checks and revocation. Keep the credential on recoverable transport errors.
- [ ] Change the iOS build version to 0.2.0 (2) and document the operator setup in `ios/README.md`.
- [ ] Review the iOS request and response models against Task 1. Build with the existing macOS workflow and verify the unsigned IPA.

## Task 3 — HTTPS deployment and device acceptance

- [ ] Configure the selected HTTPS endpoint to forward only `http://127.0.0.1:8787`.
- [ ] Verify the HTTPS endpoint accepts only the expected routes and requests. Install the updated build through the existing owner-approved signing flow.
- [ ] With Wi-Fi disabled, pair from the phone, verify connection, and confirm the server-side record. Revoke a test pairing and confirm the phone observes the revocation.
