#!/bin/sh
# Backups of the database and the uploaded logos. Runs in the "backup" container.
#
#   loop            back up now if the last one is over a day old, then keep checking
#   now             make a backup
#   list            show the backups
#   restore FILE    replace all data with a backup
#
# A backup holds everything except .env. Keep a copy of .env somewhere safe as well.
set -eu
umask 077

# Hides "does not exist, skipping" notices.
export PGOPTIONS="-c client_min_messages=warning"

BACKUPS=/backups
STORAGE=/storage
APP_USER=1000
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
trap 'exit 143' TERM INT

fail() {
    echo "$1" >&2
    exit 1
}

make_backup() {
    prefix=$1
    rm -rf "$WORK/new"
    mkdir "$WORK/new"
    pg_dump --format=custom --file="$WORK/new/database.dump" "$PGDATABASE"
    # Everything but the placeholder that keeps the folder in Git.
    tar -cf "$WORK/new/storage.tar" -C "$STORAGE" --exclude=.gitkeep .
    (cd "$WORK/new" && sha256sum database.dump storage.tar >checksums)
    name="$prefix-$(date -u +%Y%m%d-%H%M%S).tar"
    # Named only when complete, so half a backup never looks like a whole one.
    tar -cf "$BACKUPS/.$name.part" -C "$WORK/new" database.dump storage.tar checksums
    mv "$BACKUPS/.$name.part" "$BACKUPS/$name"
    rm -rf "$WORK/new"
    echo "Saved backups/$name"
}

remove_old() {
    # Only the daily ones. Those made by hand or before a restore stay until you delete them.
    find "$BACKUPS" -maxdepth 1 -name 'daily-*.tar' -mtime "+$BACKUP_KEEP_DAYS" -delete
    find "$BACKUPS" -maxdepth 1 -name '.*.part' -mmin +60 -delete
}

run_loop() {
    while :; do
        # A computer that was off at a fixed hour would miss it, so look at the age instead.
        if [ -z "$(find "$BACKUPS" -maxdepth 1 -name 'daily-*.tar' -mmin -1440)" ]; then
            # A separate process, because "set -e" is off inside the condition of an "if".
            if sh "$0" daily; then remove_old; else echo "The backup failed" >&2; fi
        fi
        sleep 600 &
        wait $!
    done
}

restore() {
    file="$BACKUPS/$(basename "$1")"
    [ -f "$file" ] || fail "There is no backups/$(basename "$1")"

    mkdir "$WORK/old"
    tar -xf "$file" -C "$WORK/old" database.dump storage.tar checksums ||
        fail "This file is not a complete BizLedger backup. Nothing was changed."
    (cd "$WORK/old" && sha256sum -c checksums >/dev/null 2>&1) ||
        fail "This backup is damaged. Nothing was changed."
    mkdir "$WORK/old/storage"
    tar -xf "$WORK/old/storage.tar" -C "$WORK/old/storage"

    users=$(psql -XAt -d postgres -v "name=$PGDATABASE" <<'SQL'
SELECT count(*) FROM pg_stat_activity WHERE datname = :'name';
SQL
    )
    [ "$users" = 0 ] || fail "BizLedger is still running. First: docker compose stop frontend backend worker"

    echo "Saving the present data first"
    make_backup before-restore

    # Restored beside the present database, which is replaced only when all of it worked.
    dropdb --if-exists "${PGDATABASE}_restoring"
    dropdb --if-exists bizledger_replaced
    createdb "${PGDATABASE}_restoring"
    if ! pg_restore --exit-on-error --no-owner -d "${PGDATABASE}_restoring" "$WORK/old/database.dump"; then
        dropdb "${PGDATABASE}_restoring"
        fail "The restore failed. Nothing was changed."
    fi
    psql -Xq -v ON_ERROR_STOP=1 -d postgres --single-transaction -v "name=$PGDATABASE" <<'SQL'
ALTER DATABASE :"name" RENAME TO bizledger_replaced;
SELECT :'name' || '_restoring' AS restoring \gset
ALTER DATABASE :"restoring" RENAME TO :"name";
SQL
    dropdb bizledger_replaced

    find "$STORAGE" -mindepth 1 -maxdepth 1 ! -name .gitkeep -exec rm -rf {} +
    cp -R "$WORK/old/storage/." "$STORAGE/"
    find "$STORAGE" -mindepth 1 ! -name .gitkeep -exec chown "$APP_USER:$APP_USER" {} +
    chown "$APP_USER:$APP_USER" "$STORAGE"
    echo "Restored $(basename "$file"). Now: docker compose up -d --wait"
}

case "${1:-}" in
loop) run_loop ;;
daily) make_backup daily ;;
now) make_backup manual ;;
list) ls -lh "$BACKUPS" ;;
restore) [ -n "${2:-}" ] || fail "Name the backup file"; restore "$2" ;;
*) fail "Use: now, list, or restore FILE" ;;
esac
