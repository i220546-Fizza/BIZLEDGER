# Security

The review for Milestone 7 read every route, the sign-in code, file uploads, email,
exports, the containers and the web server, and checked all dependencies.

## What protects the data

| Risk | Protection |
| --- | --- |
| Seeing another company's data | Permission check on every company route, ids always looked up with the company, foreign keys that include the company. Tests try every route as an outsider. See [access control](access-control.md) |
| Stolen or guessed passwords | Argon2id, limits per account and per address, one-time links stored as hashes |
| Stolen sessions | 15-minute access tokens kept in memory, refresh tokens replaced at each use in a cookie that scripts cannot read |
| SQL injection | All queries go through SQLAlchemy with bound values |
| Harmful scripts in the page | React escapes all text, and a Content-Security-Policy allows only the app's own scripts |
| Harmful uploads | Logos only, limited in size, decoded and saved again as PNG under a new name |
| Formulas in exported CSV | Text that a spreadsheet would run is neutralised |
| Changed records | Triggers in PostgreSQL protect approved cash memos, payments and the activity log |
| Leaked secrets | Only in `.env`, which Git ignores. Mailbox passwords are encrypted in the database |
| Too many requests | 20 a second for each address, with room for short bursts, besides the sign-in limits |

## Found and fixed in Milestone 7

- **Company mail servers could be private addresses.** An administrator could have used
  the email settings to probe other machines beside the server. In production only
  servers on the internet are allowed now, and the address that was checked is the
  one that is used.
- **Browser protections** were missing on some files, and there was no
  Content-Security-Policy.
- **There was no general request limit** besides the ones for passwords and email.
- **The web server's log** contained search words, which can be customer names.
- **A line break in a company's name** made emails fail with a server error.

## Known limits

- **Pillow 13.0.0 has a published weakness, CVE-2026-137940,** without a fixed version
  on 27 December 2026. It crashes programs that use Pillow's `ImageMath` with special TIFF
  files. BizLedger does not use `ImageMath`. Update Pillow when a fix is out.
- Anyone who can open the app can register, and email addresses are not verified. A new
  account sees no records, and an administrator confirms the person before giving access.
  The Register page does reveal whether an email already has an account.
- There is no second sign-in step (such as a code from a phone).
- Backups are not encrypted. See [backups](backups.md).
- When email is off, an administrator sees the password links they create.
- Behind Docker Desktop, all visitors seem to have one address, so limits per
  address are shared. On a Linux server each visitor has their own.
- This was a review by the author of the code, not an independent test. Consider one
  before you store data for many people.

## Check dependencies again

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install pip-audit
.\.venv\Scripts\python.exe -m pip_audit -r requirements.txt --no-deps --disable-pip
cd ..\frontend
npm.cmd audit
```
