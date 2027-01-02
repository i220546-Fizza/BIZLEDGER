# Backups

The `backup` service starts with BizLedger. Once a day it saves the database and the
uploaded logos as one file in the `backups` folder, `daily-<date>-<time>.tar` (UTC),
and deletes daily files older than `BACKUP_KEEP_DAYS` (30). If the computer was off,
it catches up within ten minutes of starting.

`docker compose ps` shows `backup` as **unhealthy** when there is no daily backup
from the last 26 hours. `docker compose logs backup` then says why.

> **Two things are up to you.**
>
> 1. **Copy the `backups` folder to another place,** such as an external drive or
>    cloud storage. A backup on the same disk is lost with the disk. The files hold all
>    customer and financial data and are not encrypted, so choose a private place.
> 2. **Keep a copy of `.env` somewhere else,** such as a password manager. It is not in
>    the backup. Without its `ENCRYPTION_KEY`, saved mailbox passwords must be entered again.

The commands below are the same in PowerShell and on Linux. Run them in the
`BizLedger` folder.

## Make one now, or see them

```powershell
docker compose exec backup sh /backup.sh now
docker compose exec backup sh /backup.sh list
```

Those made by hand (`manual-`) or before a restore (`before-restore-`) stay until you
delete them.

## Restore

This replaces **all** present data with the backup. The present data is saved first as
`before-restore-...tar`, so you can go back.

```powershell
docker compose stop frontend backend worker
docker compose exec backup sh /backup.sh restore daily-20270101-090000.tar
docker compose up -d --wait
```

The backup is checked first, and restored next to the present database. That is only
replaced when everything worked. A damaged or incomplete file changes nothing.

## On a new computer

1. Install BizLedger there. Put the `ENCRYPTION_KEY` from your saved `.env` in the
   new `.env`. The other values may be new.
2. Start it with `docker compose up --build -d --wait`.
3. Copy the backup file into its `backups` folder and restore it as above. Your
   accounts and passwords come with it.

A backup from an older version is brought up to date when BizLedger starts. A backup
from a newer version needs that newer version.

## Try it

Restore a backup on another computer now and then. Only that proves that your
copies and your `.env` are usable.

## What was tested

On Linux: a restore after losing logos and changing the database, and a restore onto
an empty installation with another database password. The data was the same line by
line, sign-in worked, the mailbox password could be read, and the database still
refused changes to approved cash memos, payments and the activity log. Also damaged,
cut off and missing files, a restore while BizLedger runs, a database that is down
during a backup, and deleting old files. Not tested on Windows.
