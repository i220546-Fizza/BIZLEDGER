# Access control

## Roles

A role belongs to one person in one company, so someone can be a Manager in
Everfine Printers and a Viewer in Hashir Associates.

| | Company profile | Edit profile and logo | See employees | Manage employees | See activity |
| --- | --- | --- | --- | --- | --- |
| Super Admin | every company | yes | yes | yes | yes, with sign-ins |
| Company Admin | yes | yes | yes | yes | yes |
| Manager | yes | | yes | | |
| Accountant | yes | | | | |
| Sales Employee | yes | | | | |
| Viewer | yes | | | | |

Only a super admin can add or deactivate a company, or deactivate a whole
account. Super Admin is a flag on the account, not a company role: it cannot be
given in the app, only on the server with `app.cli create-super-admin`.

Later modules add their own permissions to these roles by migration.

## How a request is checked

1. Every route except sign-in, password links and health needs a valid access token.
2. The account and its session are looked up each time, so signing out or
   deactivating someone works at once.
3. Routes under `/companies/{company_id}` declare the permission they need
   (`requires(...)` in `app/api/deps.py`). It is looked up for that person in that
   company.
4. An outsider gets the same 404 as for a company that does not exist. A member
   without the permission gets 403.
5. A record inside a company is always looked up by its id **and** the company id.

`tests/test_isolation.py` reads the list of routes from the API and tries each
one as an outsider, so a route added later is covered automatically.

## Tokens and passwords

| | Lifetime | Where it is |
| --- | --- | --- |
| Access token (JWT) | 15 minutes | Browser memory only |
| Refresh token | 7 days, replaced at each use | `HttpOnly`, `SameSite=Strict` cookie; only its hash is in the database |
| Password link | 72 hours for a new person, 1 hour for a reset | Works once; only its hash is in the database |

Passwords are hashed with Argon2id. Using a replaced refresh token ends the
session, because it means a copy exists. Setting a password signs out the
person's other devices.

## Who may see a password link

A link gives full use of an account. Without email, the app shows it to the
administrator who created it, but only if that administrator manages **every**
company the person belongs to. Otherwise a super admin has to create it. Someone
who has not set a password yet cannot be added to a second company by another
administrator.

One limit remains: an administrator who is shown a link could use it. Set up
email to close this, because the link then goes only to the employee.
