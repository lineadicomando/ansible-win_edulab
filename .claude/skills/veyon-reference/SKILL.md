---
name: veyon-reference
description: Veyon access control rules (AccessControl/Rules) and LDAP/AD wiring incl. Samba AD DC — bind DN, base DN, object trees, attributes, filters, locations; what the veyon role does not manage
---

# Veyon — access control and LDAP reference

The win_workman veyon role (**veyon-deploy**) manages install, keypair, auth method and
lab network objects, **not** access control or LDAP: set those in the Veyon
Configurator, or push them with `veyon-cli config set` / `config import` from a `local/`
playbook.

## Access control rules

**Denied by default**: an empty rule list denies everything, so at least one *Allow*
rule is needed. Rules run in order; **the first match wins**.

A rule: name, description, *always process* (act without evaluating conditions),
*invert conditions* (NOT over all of them); conditions in one rule are **AND**ed, OR is
separate rules. Action: allow, deny, ask the logged-on user, or none (disabled).

| Condition | True when |
|-----------|-----------|
| Member of user group | the connecting user is in the group |
| Computer location | the client is in the location |
| Same location | accessing and client computer share a location |
| Access to localhost | the Master connects to its own computer |
| Common groups | Master user and client user share a group |
| User already logged on / No user logged on | someone is / nobody is logged on on the client |

Specific rules on top, a catch-all deny last. The usual school shape:

```
[1] Localhost   → access to localhost         → allow
[2] Teachers    → member of group "Teachers"  → allow   (+ "same location": own classroom only)
[3] Deny all    → always process              → deny
```

Without rule 3 everyone gets in; with it first nobody does. In the JSON config:

```json
{ "AccessControl/Rules": [
    { "Name": "Localhost", "Action": 1, "Conditions": { "IsLocalhost": true } },
    { "Name": "Teachers",  "Action": 1, "Conditions": { "UserInGroup": "Teachers" } },
    { "Name": "Deny all",  "Action": 2, "AlwaysProcess": true } ] }
```

Rules are enforced by the Service, so they must be on **every client**: `veyon-cli
config import <file>`, restart `VeyonService`. Test: Configurator → Access control →
**Test** (user, accessing host, client host → matching rule).

| Symptom | Cause | Fix |
|---------|-------|-----|
| Denied despite an allow rule | a deny matches first | move the allow above it |
| Everyone gets access | no final deny | append one with no conditions |
| Group condition never matches | group not resolvable via LDAP | `veyon-cli ldap query groups` |
| Rules ignored on clients | config never imported there | import on every client |

## LDAP / Active Directory

Populates locations and computers and resolves groups for the rules. OpenLDAP and AD,
Samba AD DC included (the test DC here).

| Field | OpenLDAP | AD / Samba |
|-------|----------|------------|
| Server, port | `ldap.example.test`, 389 / 636 LDAPS | `dc01.example.test`, 389 / 636 |
| Bind DN | `cn=veyon,ou=serviceaccounts,dc=example,dc=test` | `CN=veyon,CN=Users,DC=example,DC=test` |
| Users / groups tree | `ou=users` / `ou=groups` | `CN=Users` or a dedicated OU |
| Computers tree | `ou=computers` | `CN=Computers` or a dedicated OU |
| Login attribute | `uid` | `sAMAccountName` |
| Group member attribute | `memberUid` or `member` | `member` (full DN; member identification *distinguished names*) |
| Hostname attribute | `cn` | `cn` or `dNSHostName` |

- A dedicated service account, authenticated bind (anonymous only if the server allows it
  and the data is not sensitive); its password in the vault
  (**win-edulab-vault**).
- Trees are **relative to the base DN**; recursive search for sub-OUs. Discover the base
  DN: `veyon-cli ldap autoconfigurebasedn ldap://<dc>/ [<bind dn> <password>]`.
- Filters, RFC 2254: `(objectClass=computer)`,
  `(&(objectClass=user)(!(userAccountControl:1.2.840.113556.1.4.803:=2)))` (enabled AD
  users), `(&(objectClass=group)(cn=veyon-*))`.
- Samba: nested groups need *query all indirect group memberships*; LDAPS may need
  `ldap server require strong auth = no` on the DC.
- Locations from LDAP: by computer groups (one per classroom), containers/OUs, or a
  custom attribute; then Locations and computers → Backend → **LDAP**. This project's
  `win_workman_veyon_labs` fills locations from the inventory instead: one or the other.
- Verify: `veyon-cli ldap query users|groups|computers|locations`.

| Symptom | Cause | Fix |
|---------|-------|-----|
| Connection refused | host or port | firewall, 389/636 |
| Bind failed | bind DN or password | recheck both (vault) |
| No computers | base DN or filter | `ldap query computers`, widen the filter |
| Groups empty | member attribute | switch `memberUid` / `member` |
| Locations empty | backend still manual | set it to LDAP |
| User missing from a group | nested groups | enable indirect membership queries |

## Classroom features

From the Master or `veyon-cli`: `demo start|stop` (port 11400), `lock start|stop`,
`remoteaccess`, `power on|reboot|shutdown`, `message send`, `filetransfer send`,
`screenshot`, `config get|set|import|export`, `networkobjects`, `authkeys`,
`service status|start|stop`. Veyon's Wake-on-LAN needs MACs in the network objects; this
project wakes PCs with the `wol` role from `ansible_mac`.
