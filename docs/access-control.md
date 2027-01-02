# Access control

## Roles

A role belongs to one person in one company, so someone can be a Manager in
Everfine Printers and a Viewer in Hashir Associates.

| | Company profile and logo | Employees | Activity | Customers | Products and categories |
| --- | --- | --- | --- | --- | --- |
| Super Admin | change, every company | manage | see, with sign-ins | change | change |
| Company Admin | change | manage | see | change | change |
| Manager | see | see | | change | change |
| Accountant | see | | | change | see |
| Sales Employee | see | | | change | see |
| Viewer | see | | | see | see |

Only a super admin can add or deactivate a company, or deactivate a whole
account. Super Admin is a flag on the account, not a company role: it cannot be
given to someone else in the app, only on the server with `app.cli create-super-admin`.

This split is an assumption to confirm. It is data in `role_permissions`, so a
migration can change it without changing code. Later modules add their own
permissions the same way.

| | Quotations | Cash memos | Approve, cancel, credit | Tax rates, numbering, design |
| --- | --- | --- | --- | --- |
| Super Admin, Company Admin | write, issue, convert | write drafts | yes | change |
| Manager | write, issue, convert | write drafts | yes | see |
| Accountant, Sales Employee | write, issue, convert | write drafts | | see |
| Viewer | see | see | | see |

| | Payments and ledgers | Email documents, delivery log | Reports | Email settings |
| --- | --- | --- | --- | --- |
| Super Admin, Company Admin | record, apply, void | yes | yes | change |
| Manager, Accountant | record, apply, void | yes | yes | |
| Sales Employee | see | yes | | |
| Viewer | see | | yes | |

Converting a quotation needs the permission to write cash memo drafts as well.

## Registering

Anyone who can open the app can register. The first account is a super admin, except in
production, where `app.cli` has to create it first. Every later account belongs to no
company: it can sign in, but company records, employees and the account list are refused.

An administrator gives access by adding the same email under Employees. Registering does
not prove that the email is the person's own, so the administrator has to say whether it
was them. If it was not, the account is taken back: its password, recovery code and
sessions are removed, and the real person gets a password link.

## How a request is checked

1. Every route except sign-in, registration, password resets and health needs a valid access token.
2. The account and its session are looked up each time, so signing out or
   deactivating someone works at once.
3. Routes under `/companies/{company_id}` declare the permission they need
   (`requires(...)` in `app/api/deps.py`). It is looked up for that person in that
   company.
4. An outsider gets the same 404 as for a company that does not exist. A member
   without the permission gets 403.
5. A record inside a company is always looked up by its id **and** the company id.
6. Where one record points to another, such as a product to its category, the
   database foreign key includes the company, so PostgreSQL refuses a mix as well.

`tests/test_isolation.py` reads the list of routes from the API and tries each
one as an outsider, so a route added later is covered automatically.

## Tokens and passwords

| | Lifetime | Where it is |
| --- | --- | --- |
| Access token (JWT) | 15 minutes | Browser memory only |
| Refresh token | 7 days, replaced at each use | `HttpOnly`, `SameSite=Strict` cookie; only its hash is in the database |
| Recovery code | Until used or replaced | Works once, then a new one is shown; only its hash is in the database |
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
