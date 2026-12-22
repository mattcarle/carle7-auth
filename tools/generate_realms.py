"""Generates realm-prod.json and realm-dev.json (one source, so dev and prod can't drift apart).

Run with:  py tools/generate_realms.py     (or python3 on Linux/macOS)

Prod secrets are ${PLACEHOLDERS} that Keycloak fills from environment variables at import time
(see docker-compose.yml / .env.example). Dev uses fixed, public, dev-only values.
"""
import json
import uuid
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC = "https://carle7.com"

# clientId -> (display name, path prefix, dev origins the app is reached on while developing)
APPS = {
    "bp-monitor": ("BP Monitor", "/bp-monitor", ["5175", "8082"]),
    "energytracker": ("Energy Tracker", "/energytracker", ["5173", "8443"]),
    "energytracker2": ("Energy Tracker 2", "/energytracker2", ["5173", "8443"]),
    "wordwang": ("WordWang", "/wordwang", ["5174", "8081"]),
    "portfolio-tracker": ("Portfolio Tracker", "/portfolio-tracker", ["5176", "8083"]),
}
# clientId -> login theme (a folder under themes/): that app's own look on the login/registration pages.
LOGIN_THEMES = {"bp-monitor": "bp-monitor", "energytracker": "energytracker", "energytracker2": "energytracker", "wordwang": "wordwang",
                "portfolio-tracker": "portfolio-tracker"}
# Roles gate the restricted apps (energytracker, wordwang) and the admin areas of the open ones: bp-monitor is open to any
# account, portfolio-tracker is open to any account too and its administration needs portfolio-tracker-admin.
ROLES = {
    "energytracker-admin": "Full access to Energy Tracker (both instances): data, Growatt, setup",
    "energytracker-user": "View-only access to Energy Tracker (both instances)",
    "wordwang-admin": "WordWang admin pages",
    "portfolio-tracker-admin": "Portfolio Tracker administration (users, securities)",
}


# The shared Demo account: anyone can try the apps in DEMO_CLIENTS without registering. Its password is public on purpose
# (it is also written in the login theme's login.ftl, which shows a "Log in as Demo" link for these clients: keep the two in
# step). It has no roles at all, so it cannot reach the Keycloak account console and change the shared password.
DEMO_EMAIL = "demo@carle7.com"
DEMO_PASSWORD = "demo-try-it-out"
DEMO_CLIENTS = {"bp-monitor", "portfolio-tracker"}


def secret_name(client_id: str) -> str:
    return client_id.upper().replace("-", "_") + "_CLIENT_SECRET"


def client(client_id, dev):
    name, path, ports = APPS[client_id]
    if dev:
        origins = [f"{scheme}://localhost:{p}" for p in ports for scheme in ("http", "https")]
        secret = f"dev-secret-{client_id}"
    else:
        origins = [PUBLIC]
        secret = "${" + secret_name(client_id) + "}"
    # Redirect URIs are refined per app when each is migrated (phase 3+).
    redirects = [f"{o}{path}/*" for o in origins]
    if dev:
        redirects += [f"{o}/*" for o in origins if not o.endswith((":5173", ":5174", ":5175", ":5176"))]
    return {
        "clientId": client_id,
        "name": name,
        "enabled": True,
        # Where Keycloak's error pages (e.g. "Action expired") send people: its "Back to Application" link only exists
        # when the client has a baseUrl. The app redirects a logged-out visitor on to the login page.
        "baseUrl": f"{origins[0]}{path}/",
        "protocol": "openid-connect",
        "publicClient": False,
        "secret": secret,
        "standardFlowEnabled": True,
        "implicitFlowEnabled": False,
        "directAccessGrantsEnabled": False,
        "serviceAccountsEnabled": False,
        "redirectUris": redirects,
        "webOrigins": [],
        "attributes": {
            **({"login_theme": LOGIN_THEMES[client_id]} if client_id in LOGIN_THEMES else {}),
            **({"demo_login": "true"} if client_id in DEMO_CLIENTS else {}),
            "pkce.code.challenge.method": "S256",
            "post.logout.redirect.uris": "##".join(redirects),
        },
        "protocolMappers": [{
            "name": "realm roles",
            "protocol": "openid-connect",
            "protocolMapper": "oidc-usermodel-realm-role-mapper",
            "config": {
                "claim.name": "roles",
                "multivalued": "true",
                "jsonType.label": "String",
                "id.token.claim": "true",
                "access.token.claim": "true",
                "userinfo.token.claim": "true",
            },
        }],
    }


def realm(dev):
    r = {
        "realm": "carle7",
        "displayName": "carle7.com",
        "enabled": True,
        # Accounts: email is the login, self-registration on, email must be verified before first login.
        "registrationAllowed": True,
        "registrationEmailAsUsername": True,
        "loginWithEmailAllowed": True,
        "duplicateEmailsAllowed": False,
        "verifyEmail": True,
        "resetPasswordAllowed": True,
        "rememberMe": True,
        # Without "Remember me": the Keycloak defaults (30 min idle, 10 h max, session cookie). With it: a persistent cookie
        # and these longer limits (they are 0 = "same as normal" by default, which made the checkbox do nothing visible).
        # Apps re-check the login whenever their own short session ends, so this is how long someone stays logged in.
        # Passkeys (WebAuthn) alongside passwords: the login page offers them in the email field (autofill) and a button.
        # The relying-party id is left blank, so it follows the host (auth.carle7.com / localhost); the name is what the
        # browser shows when creating a passkey. Users add one from an app (kc_action=webauthn-register-passwordless).
        "webAuthnPolicyPasswordlessPasskeysEnabled": True,
        "webAuthnPolicyPasswordlessRpEntityName": "carle7.com",
        "emailTheme": "carle7",  # themes/carle7/email: the wording of the verify-email and password-reset emails
        # How long the links in those emails work (seconds), per action; the realm-wide default is 5 minutes.
        "attributes": {
            "actionTokenGeneratedByUserLifespan.verify-email": str(24 * 3600),
            "actionTokenGeneratedByUserLifespan.reset-credentials": str(30 * 60),
        },
        "ssoSessionIdleTimeoutRememberMe": 30 * 24 * 3600,
        "ssoSessionMaxLifespanRememberMe": 90 * 24 * 3600,
        "editUsernameAllowed": False,
        "sslRequired": "none" if dev else "external",
        "passwordPolicy": "length(10) and notUsername and notEmail",
        "bruteForceProtected": True,
        "failureFactor": 5,
        "waitIncrementSeconds": 60,
        "maxFailureWaitSeconds": 900,
        "eventsEnabled": True,
        "eventsExpiration": 2592000,
        "eventsListeners": ["jboss-logging"],
        "roles": {"realm": [{"name": n, "description": d} for n, d in ROLES.items()]},
        "clients": [client(c, dev) for c in APPS],
    }
    if dev:
        # Mailpit (see docker-compose.dev.yml): all mail is caught at http://localhost:8025
        r["smtpServer"] = {"host": "mailpit", "port": "1025", "from": "noreply@carle7.test",
                           "fromDisplayName": "carle7 (dev)"}
        r["users"] = [
            user("admin@carle7.test", "Dev Admin", list(ROLES)),
            user("alice@carle7.test", "Alice Nobody", []),
            user("bob@carle7.test", "Bob Newcomer", ["energytracker-user"]),
            demo_user(),
        ]
    else:
        r["smtpServer"] = {
            "host": "${SMTP_HOST}", "port": "${SMTP_PORT}", "from": "${SMTP_FROM}",
            "fromDisplayName": "carle7.com", "auth": "true", "user": "${SMTP_USER}",
            "password": "${SMTP_PASSWORD}", "starttls": "true",
        }
        # Realm import only happens when the realm does not exist yet; on the live realm the Demo user is created with kcadm
        # (see README). It is listed here so a rebuilt realm has it too.
        r["users"] = [demo_user()]
    return r


def demo_user():
    user_ = user(DEMO_EMAIL, "Demo Account", [])
    user_["realmRoles"] = []  # not even default-roles-carle7: no account console access
    user_["credentials"] = [{"type": "password", "value": DEMO_PASSWORD, "temporary": False}]
    return user_


def user(email, full_name, roles):
    first, _, last = full_name.partition(" ")
    return {
        # A fixed id (so a stable OIDC `sub`): after `dev-idp.sh reset` the apps' local rows still match these users.
        "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, email)),
        "username": email, "email": email, "emailVerified": True, "enabled": True,
        "firstName": first, "lastName": last,
        # An imported user gets only the roles listed here. default-roles-<realm> carries offline_access and the
        # account client's view-profile / manage-account, without which the Account console fails with a 401.
        "realmRoles": ["default-roles-carle7", *roles],
        "credentials": [{"type": "password", "value": "dev-password-1", "temporary": False}],
    }


# The email theme looks an app's display name up by client id (the link in the email carries it): keep that list in step.
_emails = ROOT / "themes/carle7/email/messages/messages_en.properties"
_text = _emails.read_text(encoding="utf-8")
_head, _rest = _text.split("# BEGIN apps", 1)
_tail = _rest.split("# END apps", 1)[1]
_lines = "".join(f"appName.{cid}={name}\n" for cid, (name, _p, _o) in APPS.items())
_emails.write_text(f"{_head}# BEGIN apps (generated by tools/generate_realms.py from APPS; do not edit)\n{_lines}# END apps{_tail}",
                   encoding="utf-8", newline="\n")

for dev, fname in ((False, "realm-prod.json"), (True, "realm-dev.json")):
    (ROOT / fname).write_text(json.dumps(realm(dev), indent=2) + "\n", encoding="utf-8")
    print("wrote", fname)
