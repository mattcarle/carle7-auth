# carle7-auth

The shared identity provider for the carle7.com apps: [Keycloak](https://www.keycloak.org/) (OpenID
Connect) with its own Postgres database. It owns accounts (email, password, email verification,
password reset; passkeys later). Each app keeps its own data keyed by the account's `sub` and decides
for itself who may use it. See `carle7-edge/docs/shared-auth-plan.md` for the full plan.

Realm `carle7`: email is the login, self-registration is on, and an account can't log in until its
email is verified. Roles `energytracker-admin` and `wordwang-admin` gate the restricted apps;
bp-monitor and portfolio-tracker are open to any account (they create their own profile on first
login). One confidential OIDC client per app (`bp-monitor`, `energytracker`, `energytracker2`,
`wordwang`, `portfolio-tracker`), PKCE on, and the user's roles are in the ID token's `roles` claim.

## Layout

| File | Purpose |
|---|---|
| `tools/generate_realms.py` | Single source for both realm files. Edit this, then `py tools/generate_realms.py`. |
| `realm-prod.json` | Generated. Secrets are `${PLACEHOLDERS}` filled from `.env` at import. |
| `realm-dev.json` | Generated. Fixed dev-only secrets, test users, Mailpit as SMTP. |
| `docker-compose.yml` | Production: Keycloak (heap capped) + Postgres on the `carle7-edge` network. |
| `docker-compose.dev.yml` | Local: Keycloak on `localhost:8180` + Mailpit on `localhost:8025`. |
| `backup.sh` | Daily `pg_dump` to `~/docker-backup/carle7-auth` (14 days kept). |

## Per-app login theme

`themes/bp-monitor/` is a Keycloak login theme (child of the standard `keycloak.v2` theme: colours, spacing, wording and logo
only, so the security behaviour is Keycloak's own). It is used for the `bp-monitor` client's login, registration, verify-email,
password and error pages. Its colours mirror `bp-monitor/frontend/src/styles.css`; keep the two in step. To theme another app,
add a folder under `themes/`, mount it in both compose files and add it to `LOGIN_THEMES` in `tools/generate_realms.py`.
`themes/energytracker/` is a child of the bp-monitor theme (purple palette, bolt logo, wording) used by both `energytracker` and
`energytracker2`; a stylesheet change there needs its `?v=` in `theme.properties` bumped.
`themes/wordwang/` is the same kind of child theme (pink palette, "WW" logo) for the `wordwang` client, and `themes/portfolio-tracker/` (blue palette, chart logo) for `portfolio-tracker`.
New accounts register with email + name, verify the email, then choose a password (Keycloak's flow).
Not themed: emails (one email theme per realm) and the account console behind the "Account" link.

**On the production server** the realm already exists, so the client setting is not re-imported. After adding or renaming a
theme, set it once on the client (and recreate the container, since production caches themes):

```bash
docker exec carle7-auth-keycloak-1 sh -c '
  K=/opt/keycloak/bin/kcadm.sh
  $K config credentials --server http://localhost:8080 --realm master \
     --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"
  ID=$($K get clients -r carle7 -q clientId=bp-monitor --fields id --format csv --noquotes)
  $K update clients/$ID -r carle7 -s attributes.login_theme=bp-monitor'
docker compose up -d --force-recreate keycloak
```

## Emails (verify email, password reset)

`themes/carle7/email/` holds the wording of the two emails (`messages/messages_en.properties`) and the realm uses it (`emailTheme`;
Keycloak allows one email theme per realm, so it is shared by all apps). The app's name comes from the link in the email, which carries
`client_id=<app>`: the `.ftl` files look it up in the `appName.<clientId>` lines, falling back to `appName.default` ("carle7.com").
Those lines are generated from `APPS` in `tools/generate_realms.py`, so a new app only needs adding there (then `py tools/generate_realms.py`).
Subjects cannot name the app (Keycloak gives them no arguments), so they are generic. The links last 24 hours (verify) and 30 minutes
(reset), set per action in the realm's `attributes`; the verify wording says "24 hours" literally (Keycloak would print 86400 s as
"1 day"), so change both together. On the live realm (the import only applies to a new realm), pull, set them once, and recreate the
container to mount the new theme folder:

```bash
docker exec carle7-auth-keycloak-1 sh -c '
  K=/opt/keycloak/bin/kcadm.sh
  $K config credentials --server http://localhost:8080 --realm master \
     --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"
  $K update realms/carle7 -s emailTheme=carle7 \
     -s '"'"'attributes."actionTokenGeneratedByUserLifespan.verify-email"=86400'"'"' \
     -s '"'"'attributes."actionTokenGeneratedByUserLifespan.reset-credentials"=1800'"'"''
docker compose up -d --force-recreate keycloak   # needed once: mounts themes/carle7
```

## Error pages: the way back

Keycloak's error pages (for example "Action expired" when a reset link is used twice) only show a link back when the client has a
`baseUrl`, so every client gets one (`https://carle7.com/<app>/`, from `APPS`); the app sends a logged-out visitor on to log in. The BP
Monitor theme words that link "Log in again". The import only applies to a new realm; on the live realm set it per client, e.g.:

```bash
docker exec carle7-auth-keycloak-1 sh -c '
  K=/opt/keycloak/bin/kcadm.sh
  $K config credentials --server http://localhost:8080 --realm master \
     --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"
  for c in bp-monitor energytracker energytracker2 wordwang portfolio-tracker; do
    ID=$($K get clients -r carle7 -q clientId=$c --fields id --format csv --noquotes)
    $K update clients/$ID -r carle7 -s baseUrl=https://carle7.com/$c/
  done'
```

## "Remember me" lifetimes

Without "Remember me" a login lasts Keycloak's defaults (30 min idle, 10 h max) and its cookie ends with the browser session. With it,
the cookie is persistent and the limits are 30 days idle / 90 days max (`ssoSessionIdleTimeoutRememberMe` /
`ssoSessionMaxLifespanRememberMe` in `tools/generate_realms.py`). The apps' own sessions are short and silently re-check the login, so
this is how long someone stays logged in. The import only applies to a new realm; on the live realm set them once:

```bash
docker exec carle7-auth-keycloak-1 sh -c '
  K=/opt/keycloak/bin/kcadm.sh
  $K config credentials --server http://localhost:8080 --realm master \
     --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"
  $K update realms/carle7 -s ssoSessionIdleTimeoutRememberMe=2592000 -s ssoSessionMaxLifespanRememberMe=7776000'
```

## Local development

```bash
docker compose -f docker-compose.dev.yml up -d     # first start takes ~30s
```

- Issuer for the apps' dev profiles: `http://localhost:8180/realms/carle7`
- Dev admin console: <http://localhost:8180/admin/> (`admin` / `admin`)
- Mail (verification, reset): <http://localhost:8025>
- Test users (password `dev-password-1`): `admin@carle7.test` (both admin roles),
  `alice@carle7.test` (no roles), `bob@carle7.test` (no roles; use for the first-login flow)
- Dev client secrets are `dev-secret-<clientId>`.
- State lives in the container: `docker compose -f docker-compose.dev.yml down` resets everything.
- Passkeys (later) work on `localhost` but not on a bare LAN IP.

## Production (server `carle7`)

Needs carle7-edge up first (it owns the `carle7-edge` network and routes `auth.carle7.com`).

1. `cp .env.example .env`, `chmod 600 .env`, then fill it in. Random values:
   `openssl rand -base64 33 | tr -d '/+=' ` (one per secret). `SMTP_PASSWORD` is the Resend API key.
2. `./docker-up-latest.sh`
3. Daily backup, e.g. in `crontab -e`:
   `17 3 * * * ~/carle7-auth/backup.sh >> ~/docker-backup/carle7-auth/backup.log 2>&1`

**Admin console:** deliberately not exposed to the internet (the edge returns 404 for `/admin` and the
master realm). Use an SSH tunnel:

```bash
./admin-tunnel.sh                       # prints the URL: http://localhost:8190/admin/ (Ctrl+C closes the tunnel)
# or by hand: ssh -L 8190:127.0.0.1:8081 carle7
```

**Realm changes:** `--import-realm` only imports a realm that doesn't exist yet, so editing
`realm-prod.json` later does *not* change the running realm. Make later changes in the admin console
(and mirror them in `tools/generate_realms.py` so dev stays representative), or delete the realm in the
console and restart to re-import.

**Memory:** the JVM heap is capped at 512 MB (`JAVA_OPTS_KC_HEAP`) inside a 1 GB container limit,
because the host is shared. Raise both if energytracker2 is retired.

**Restore:** `gunzip -c <dump>.sql.gz | docker compose exec -T db psql -U keycloak keycloak`

## Known limitation: verify-first registration

Keycloak creates the account at registration and then requires verification before first login. It has
no built-in "verify the email before the account exists" flow, so registering with an address that
already has an account is reported as "already exists". Making it non-revealing needs a custom
registration authenticator (a Keycloak extension).

## Admin console setup note (master realm Frontend URL)

The edge blocks the master realm, but by default the admin console loads its login iframe from the
public hostname (`KC_HOSTNAME`), which fails with *"Timeout when waiting for 3rd party check iframe
message"*. The fix is a one-off setting stored in Keycloak's database (not in `realm-prod.json`): the
master realm's **Frontend URL** is `http://localhost:8190`. It survives restarts and is included in
`backup.sh` dumps, but must be set again on a fresh install (a new, empty database):

```bash
docker exec carle7-auth-keycloak-1 sh -c '
  K=/opt/keycloak/bin/kcadm.sh
  $K config credentials --server http://localhost:8080 --realm master \
     --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"
  $K update realms/master -s attributes.frontendUrl=http://localhost:8190'
```

(Or in the console: Master realm > Realm settings > General > Frontend URL.) Note: if you change the
admin password in the console, the bootstrap variables above no longer match; log in to kcadm with
the current password instead.

## Demo account

`demo@carle7.com` (first name Demo, last name Account) lets people try an app without registering. The login pages of the
clients with the attribute `demo_login=true` (`bp-monitor`, `portfolio-tracker`; set in `tools/generate_realms.py`) show
"Want to try this out without creating an account? Log in as Demo", a one-click form that posts the account's credentials to the
login. The password is public on purpose (it is in `login.ftl` and `generate_realms.py`: keep them in step), so the account has
**no roles at all**, not even `default-roles-carle7`: it cannot open the Keycloak account console and change the shared password,
and it has no access to the restricted apps. Anyone who knows the password gets only what the Demo user has.

Realm import only happens when the realm does not exist, so on the live realm create the user and the client attributes with kcadm
(then recreate the container for the template change, as for any theme change):

```bash
ssh carle7 'docker exec carle7-auth-keycloak-1 sh -c "
  K=/opt/keycloak/bin/kcadm.sh
  \$K config credentials --server http://localhost:8080 --realm master --user \"\$KC_BOOTSTRAP_ADMIN_USERNAME\" --password \"\$KC_BOOTSTRAP_ADMIN_PASSWORD\"
  for c in bp-monitor portfolio-tracker; do ID=\$(\$K get clients -r carle7 -q clientId=\$c --fields id --format csv --noquotes); \$K update clients/\$ID -r carle7 -s attributes.demo_login=true; done
  \$K create users -r carle7 -s username=demo@carle7.com -s email=demo@carle7.com -s firstName=Demo -s lastName=Account -s enabled=true -s emailVerified=true
  U=\$(\$K get users -r carle7 -q email=demo@carle7.com --fields id --format csv --noquotes)
  \$K set-password -r carle7 --userid \$U --new-password demo-try-it-out
  \$K remove-roles -r carle7 --uid \$U --rolename default-roles-carle7"'
```

Brute-force protection is realm-wide, so someone repeatedly trying wrong passwords for `demo@carle7.com` can lock the Demo account
for a short while (60 s, growing to 15 min). The one-click link uses the right password, so it only fails during such a lock.
