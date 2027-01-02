# Email

## Two kinds

| | Set up in | Used for |
| --- | --- | --- |
| Company mailbox | Settings, Email, for each company | Cash memos, quotations and receipts to customers |
| System mailbox | `SMTP_` lines in `.env` | Password links |

## Setting up a company mailbox

A Company Admin enters the mail server, port, security, username, password and the
sender customers see. Your email provider lists these. Some providers need an "app
password" made in their own settings. "Send a test to my address" sends only to you.

The password is encrypted with `ENCRYPTION_KEY` from `.env` before it is saved, and
is never shown again. Back up that key with `.env`. If it changes, enter the
passwords again. Changing the server, port, security or username also asks for the
password, so nobody can point a saved password at another server.

A password is only sent over an encrypted connection to a server with a valid
certificate.

## Sending

**Email to customer** opens with the customer's address and a message you can change.
The PDF is attached. The email is saved first and sent by the worker within seconds,
so a slow mail server does not hold you up. A cash memo is marked as sent when the
mail server accepts its email.

| Result | Meaning |
| --- | --- |
| Waiting | In the queue. After a temporary problem it shows when it is tried again |
| Sending | On its way now |
| Sent | The mail server accepted it |
| Not sent | It needs you: read the reason, then "Send again" |

A temporary problem, such as a server that does not answer, is tried again after 1, 5
and 30 minutes. A refusal is not. If the connection breaks while the email is being
handed over, it may have arrived, so BizLedger never repeats it by itself.

The Emails page is the log of the whole company. Each document also lists its own.

## Limits

200 emails an hour for each company, and 5 addresses for each email. In production
only ports 25, 465, 587 and 2525 can be used, and only mail servers on the internet. If
yours is on the server's own network, set `ALLOW_PRIVATE_MAIL_SERVERS=true` in `.env`.

## Assumptions to confirm

- Admins, Managers, Accountants and Sales Employees can email documents.
- Emails are plain text with the PDF attached.
