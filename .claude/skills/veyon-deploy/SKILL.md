---
name: veyon-deploy
description: Veyon with the win_workman veyon role — veyon, veyon-config, master vs agent, keypair lifecycle, lab locations from the inventory (win_workman_veyon_labs), veyon-cli exit codes, troubleshooting
---

# Veyon deployment — win-edulab

Veyon goes through `lineadicomando.win_workman.veyon` only: hand-written `win_package` /
`veyon-cli` tasks duplicate the role and skip its idempotency checks. Access-control
rules and LDAP, which the role does **not** manage: **veyon-reference**.

## Tasks and playbook

| Task | Effect |
|------|--------|
| `veyon` | install or upgrade; `/NoMaster` unless the host is a master |
| `veyon-on-master` | install with the Master GUI, regardless of `win_workman_veyon_master` |
| `veyon-off` | uninstall (`/S`, via the uninstall helper) |
| `veyon-config` | the configuration pass: keypair, auth method, key import, lab objects |
| `veyon-info`, `-download`, `-copy`, `-is_present` | standard |

`veyon-config` accepts an argument (`veyon-config-student`) but never reads it: master
vs agent is `win_workman_veyon_master` only. Master vs agent is fixed at install: at the
same version `veyon-on-master` (or turning the variable on) is a no-op, and so is the
reverse; run `veyon-off` first (configuration and keys survive). `on`/`off` force-close
Master, Configurator, server and worker.

`playbooks/veyon.yaml`: `veyon` + `veyon-config` on `win_managed`, or `target_hosts`:
`{ "playbook": "veyon", "inventory": "<inventory>", "e": { "target_hosts": "teacher" } }`.

## Variables (set per group, as `school` does in `group_vars/teachers|students`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `win_workman_veyon_master` | `false` | master host: installs the GUI, imports the **private** key |
| `win_workman_veyon_labs` | `[]` | masters only: inventory groups reconciled as locations, a group name or `{group, name}` |
| `win_workman_veyon_keypairs_dir` | `{{ win_workman_storage_path }}/veyon` | keypair on the **controller**; its basename is the key name (`veyon/private`) |
| `win_workman_veyon_remote_key_dir` | `{{ win_workman_remote_tmp }}\veyon\keys` | staging dir on the target; emptied at the end |
| `win_workman_veyon_cli_path` | `""` | explicit `veyon-cli.exe`; else PATH, then Program Files |
| `win_workman_veyon_lab_force_replace` | `false` | delete the location before importing instead of reconciling |
| `win_workman_veyon_lab_prune` | `false` | also remove computers not in the group (else kept, reported `unmanaged`) |
| `win_workman_veyon_no_log` | `true` | hides key material: leave on |

## What `veyon-config` does, in order

1. `keypairs_local` (`run_once`, controller): an RSA-2048 pair at
   `<keypairs_dir>/private/key.pem` and `public/key.pem`, made with `openssl genpkey` if
   neither exists, halves checked by DER fingerprint. Only one present: the play fails;
   delete the survivor and rerun.
2. `stage_remote_keys`: the public key to the target, the private one on a master
   (`no_log`).
3. `auth_method`: `Authentication/Method` set to key-file (tries
   `KeyFileAuthentication`, `key-file`, `keyfile`, `1`); a value matching `/key/i` is
   left alone.
4. `import_keys`: exports the installed key, compares fingerprints on the controller,
   imports only on mismatch (delete old, import new, restore the old one on failure): a
   rerun reports no change.
5. `networkobjects_lab`: only on a master with non-empty `win_workman_veyon_labs`.
6. `cleanup_keys`: removes staged and exported keys, in an `always` block.

Steps 3-5 notify `Restart Veyon Service`. `veyon-cli` exits `0xC0000005` after every
command over SSH (4.10.0, 4.11.5), successes included: the role reads the `[OK]` line,
the exported PEM or the value read back (`roles/veyon/files/veyon_cli.ps1`), never
`$LASTEXITCODE`. Do the same in a `run_powershell` check.

## Lab network objects

`networkobjects_lab` builds each location from the inventory and reconciles it with
`veyon-cli networkobjects dump`, row by row (`name;host;mac`; hosts compared
case-insensitively, MACs as hex digits only).

- **Location name**: a plain group name is also the location name. A master whose lab
  was made by hand under another name needs `{group: win_managed, name: Lab A}`, or the
  role adds a second location. Before the first `veyon-config` on such a master read the
  names (`veyon-cli networkobjects list` via `run_powershell`).
- **Why not a plain import**: Veyon derives an imported object's UUID from all its
  fields; Configurator objects get a random one, so an import of a changed or
  hand-made computer adds a duplicate name. The role keeps matching computers, removes
  by UUID those with an inventory name but another address or MAC (and duplicates),
  imports the missing ones, prints added / removed / unmanaged per location.
- **Asserted**: every lab group exists and has hosts; each has a host once masters are
  excluded; every remaining host has non-empty `ansible_host` and `ansible_mac` (one
  missing MAC fails the play; `wol` needs it too).

Ports, open on the clients: 11100/tcp Veyon Service (Master → client), 11400/tcp demo
server (matters on the teacher PC).

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `Invalid state: only one of private/public key exists` | half-deleted keypair | delete the remaining `key.pem`, rerun `veyon-config` |
| `veyon-cli not found. Set win_workman_veyon_cli_path.` | non-standard install dir | set it for that host |
| `Missing ansible_host or ansible_mac for host '<h>'` | inventory gap | add `ansible_mac` in `hosts.yaml` (**win-edulab-inventory**) |
| `Lab '<g>' has no agent hosts after excluding masters` | group holds only masters | point `win_workman_veyon_labs` at the student PCs' group |
| Clients invisible in Master | key never imported, or auth methods differ | rerun `veyon-config` on **both** master and agents |
| Second location named like the group next to the real one | the master's location has its own name | remove the extra by UUID, set `{group, name}`, rerun |
| Location full of entries not in the inventory | hand-added computers, kept on purpose | `win_workman_veyon_lab_prune: true`, or `_lab_force_replace: true` |
| Config change not taking effect | service not restarted | the handler fires on change; check `Get-Service Veyon*` via `run_powershell` |
