#!/usr/bin/env bash
# Puts RetainIQ on an Ubuntu server, such as Amazon Lightsail. docs/deploy-aws.md has the steps.
#   First time, and to change an answer:  curl -fsSL https://raw.githubusercontent.com/Sumit0802-afk/retainIQ/main/infra/aws/setup.sh | sudo bash
#   Afterwards:  sudo retainiq update | logs | test-email | backup | restore FILE | setup
set -euo pipefail

REPO=${RETAINIQ_REPO:-https://github.com/Sumit0802-afk/retainIQ.git}
HOME_DIR=/opt/retainiq
SETTINGS=$HOME_DIR/infra/aws/.env
BACKUPS=/var/backups/retainiq
KEEP_DAYS=14

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
stop() { printf '\n\033[33mSTOPPED: %s\033[0m\n' "$*" >&2; exit 1; }
compose() { docker compose -f "$HOME_DIR/infra/aws/docker-compose.yml" "$@"; }
saved() { [ -f "$SETTINGS" ] && sed -n "s/^$1=//p" "$SETTINGS" | tail -1 || true; }

# ask NAME "Question" [hidden]. Enter keeps the earlier answer. Reads the keyboard, because the script itself may arrive on standard input.
ask() {
    local old answer hint=''
    old=$(saved "$1")
    [ -n "$old" ] && { [ "${3:-}" = hidden ] && hint=' [Enter keeps the saved one]' || hint=" [$old]"; }
    printf '%s%s: ' "$2" "$hint" >/dev/tty
    if [ "${3:-}" = hidden ]; then read -rs answer </dev/tty; echo >/dev/tty; else read -r answer </dev/tty; fi
    answer=$(printf '%s' "${answer:-$old}" | tr -d '[:space:]')
    printf -v "$1" '%s' "$answer"
}

public_ip() {
    local token
    token=$(curl -fsS -m 3 -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60') || return 0
    curl -fsS -m 3 http://169.254.169.254/latest/meta-data/public-ipv4 -H "X-aws-ec2-metadata-token: $token" || true
}

install_tools() {
    say 'Installing Docker. This takes a minute or two.'
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq docker.io docker-compose-v2 git curl cron >/dev/null
    # Building the website needs more memory than a small server has.
    if ! swapon --show | grep -q .; then
        fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
        grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >>/etc/fstab
    fi
}

get_code() {
    if [ -d "$HOME_DIR/.git" ]; then git -C "$HOME_DIR" pull -q --ff-only; else git clone -q "$REPO" "$HOME_DIR"; fi
    ln -sf "$HOME_DIR/infra/aws/setup.sh" /usr/local/bin/retainiq
    chmod +x "$HOME_DIR/infra/aws/setup.sh"
}

ask_settings() {
    say 'Four short questions. Nothing you type here is sent to GitHub.'
    ask DOMAIN 'Website name, such as retainiq-sumit.duckdns.org'
    DOMAIN=${DOMAIN#http*://}; DOMAIN=${DOMAIN%%/*}; DOMAIN=${DOMAIN,,}
    [[ $DOMAIN =~ ^[a-z0-9-]+(\.[a-z0-9-]+)+$ && ! $DOMAIN =~ ^[0-9.]+$ ]] || stop 'That is not a website name. Use the full name, such as retainiq-sumit.duckdns.org.'
    ask SMTP_USER 'Gmail address that sends the codes'
    [[ $SMTP_USER == *@*.* ]] || stop 'That is not an email address.'
    ask SMTP_PASSWORD 'Gmail app password, 16 letters (hidden while you paste)' hidden
    [[ $SMTP_PASSWORD =~ ^[A-Za-z]{16}$ ]] || stop 'A Gmail app password has exactly 16 letters. Create one at https://myaccount.google.com/apppasswords. Your normal Gmail password does not work.'
    ask GEMINI_API_KEY 'Gemini key for the AI Assistant (hidden, or just Enter to skip)' hidden
    [[ $GEMINI_API_KEY =~ ^[A-Za-z0-9._-]*$ ]] || stop 'The Gemini key has a character that does not belong in it. Copy it again.'

    # The database keeps the password it was created with, so an earlier one is never replaced.
    local database_password; database_password=$(saved POSTGRES_PASSWORD)
    [ -n "$database_password" ] || database_password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
    # The same goes for the key of the secrets in it.
    local encryption_key; encryption_key=$(saved DATA_ENCRYPTION_KEY)
    [ -n "$encryption_key" ] || encryption_key=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
    # Readable by root and by the API's own user, and by nobody else.
    install -m 640 -g 10001 /dev/null "$SETTINGS.new"
    cat >"$SETTINGS.new" <<EOF
DOMAIN=$DOMAIN
WEBSITE_URL=https://$DOMAIN
APP_ENV=production
BEHIND_PROXY=true
POSTGRES_PASSWORD=$database_password
DATABASE_URL=postgresql://retainiq:$database_password@database:5432/retainiq
DATA_ENCRYPTION_KEY=$encryption_key
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=$SMTP_USER
SMTP_PASSWORD=$SMTP_PASSWORD
MAIL_FROM=$SMTP_USER
GEMINI_API_KEY=$GEMINI_API_KEY
EOF
    mv "$SETTINGS.new" "$SETTINGS"
}

check_name() {
    local here there
    here=$(public_ip)
    there=$(getent ahostsv4 "$DOMAIN" | awk 'NR==1 {print $1}') || true
    [ -n "$there" ] || stop "$DOMAIN does not lead anywhere yet. On https://www.duckdns.org, enter ${here:-the static IP of this server} as its current ip and press update ip. Wait a minute, then run: sudo retainiq setup"
    if [ -n "$here" ] && [ "$here" != "$there" ]; then
        stop "$DOMAIN leads to $there, but this server is $here. Correct the ip on https://www.duckdns.org, wait a minute, then run: sudo retainiq setup"
    fi
}

start() {
    say 'Building and starting RetainIQ. The first time takes 5 to 15 minutes. Keep this window open.'
    # Also gets the newest security fixes for the systems underneath.
    compose pull -q database entrance
    compose build -q --pull
    # The API reads its settings when it starts, so it always starts afresh.
    compose up -d --remove-orphans --force-recreate api website entrance
    docker image prune -f >/dev/null
}

wait_for_website() {
    local address; address="https://$(saved DOMAIN)"
    say "Waiting for $address"
    for _ in $(seq 60); do
        if curl -fsS -m 5 "$address/api/v1/health/database" 2>/dev/null | grep -q '"connected"' && curl -fsS -m 5 -o /dev/null "$address/login" 2>/dev/null; then
            say "RetainIQ is online: $address"
            return
        fi
        sleep 3
    done
    compose ps
    stop "$address does not answer yet. In Lightsail, open Networking > IPv4 Firewall and check that HTTP (80) and HTTPS (443) are both there. Then run: sudo retainiq setup. If it still fails, run: sudo retainiq logs"
}

test_email() {
    say 'Sending a test email to yourself'
    compose exec -T api python -m scripts.test_email "$(saved SMTP_USER)" || true
}

backup() {
    install -d -m 700 "$BACKUPS"
    local file; file=$BACKUPS/retainiq-$(date -u +%Y%m%d-%H%M%S).dump
    # Written under another name first, so a copy that was cut off never looks complete.
    (umask 077; compose exec -T database pg_dump -U retainiq -Fc retainiq >"$file.part") || { rm -f "$file.part"; stop 'The backup failed. Is RetainIQ running? See: sudo retainiq logs'; }
    compose exec -T database pg_restore --list <"$file.part" >/dev/null || { rm -f "$file.part"; stop 'The backup could not be read back, so it was not kept.'; }
    mv "$file.part" "$file"
    find "$BACKUPS" -name 'retainiq-*.dump' -mtime "+$KEEP_DAYS" -delete
    say "Backup saved: $file"
}

restore() {
    local file=${1:-} answer
    [ -f "$file" ] || stop "Name a backup file. These exist: $(ls -1 "$BACKUPS" 2>/dev/null | tail -5 | tr '\n' ' ')"
    printf 'This replaces everything in the database with %s. Type yes to go on: ' "$file" >/dev/tty
    read -r answer </dev/tty; [ "$answer" = yes ] || stop 'Nothing was changed.'
    backup
    compose stop api
    # All or nothing: if any part fails, the database stays as it was.
    compose exec -T database pg_restore -U retainiq -d retainiq --clean --if-exists --single-transaction <"$file" || { compose start api; stop 'The restore failed, so nothing was changed.'; }
    compose start api
    say 'The backup is back in place.'
}

schedule_backups() {
    install -d -m 700 "$BACKUPS"
    printf '%s\n' '# Made by RetainIQ. A copy of the database every night.' 'PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin' '30 20 * * * root /usr/local/bin/retainiq backup >/var/log/retainiq-backup.log 2>&1' >/etc/cron.d/retainiq-backup
    chmod 644 /etc/cron.d/retainiq-backup
}

main() {
    [ "$(id -u)" = 0 ] || stop 'Put sudo in front of the command.'
    case ${1:-setup} in
        setup) install_tools; get_code; ask_settings; check_name; start; schedule_backups; wait_for_website; test_email ;;
        update) [ -f "$SETTINGS" ] || stop 'Run this first: sudo retainiq setup'; backup; get_code; start; schedule_backups; wait_for_website ;;
        backup) backup ;;
        restore) restore "${2:-}" ;;
        logs) compose logs --tail 100 api entrance ;;
        test-email) test_email ;;
        *) stop 'Use: sudo retainiq update, logs, test-email, backup, restore or setup' ;;
    esac
}

# On one line with exit, so an update that replaces this file can't change what is already running.
main "$@"; exit
