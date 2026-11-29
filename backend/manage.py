"""Admin command line. Run from the backend directory: ``python manage.py <command>``.

  migrate                                   apply pending database migrations
  create-user USERNAME [--role admin]       create an account (password read from a prompt or stdin)
  reset-password USERNAME                   set a new password and end the user's sessions
  set-role USERNAME {admin,annotator}       change an account's role
  deactivate USERNAME / activate USERNAME   block or allow sign-in
  list-users                                show accounts
  backup --to PATH                          consistent online copy of the application database
"""
import argparse
import getpass
import sqlite3
import sys
from pathlib import Path

from core.accounts import ROLES, create_account, set_active, set_password
from core.db import connect
from core.migrate import migrate


def _password(args) -> str:
    if args.password_stdin:
        return sys.stdin.readline().rstrip('\n')
    first = getpass.getpass('Password: ')
    if first != getpass.getpass('Repeat password: '):
        raise SystemExit('Passwords do not match')
    return first


def _account_id(conn: sqlite3.Connection, username: str) -> int:
    row = conn.execute('SELECT id FROM annotators WHERE username = ?', (username,)).fetchone()
    if row is None:
        raise SystemExit(f'No account named {username!r}')
    return row['id']


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('migrate')
    create = commands.add_parser('create-user')
    create.add_argument('username')
    create.add_argument('--role', choices=ROLES, default='annotator')
    create.add_argument('--password-stdin', action='store_true')
    reset = commands.add_parser('reset-password')
    reset.add_argument('username')
    reset.add_argument('--password-stdin', action='store_true')
    role = commands.add_parser('set-role')
    role.add_argument('username')
    role.add_argument('role', choices=ROLES)
    for name in ('deactivate', 'activate'):
        commands.add_parser(name).add_argument('username')
    commands.add_parser('list-users')
    backup = commands.add_parser('backup')
    backup.add_argument('--to', required=True)
    args = parser.parse_args(argv)

    applied = migrate()
    if args.command == 'migrate':
        print('Applied:', ', '.join(applied) if applied else 'nothing (up to date)')
        return
    conn = connect()
    try:
        if args.command == 'create-user':
            try:
                account_id = create_account(conn, args.username, _password(args), args.role)
            except ValueError as error:
                raise SystemExit(str(error)) from error
            print(f'Created {args.role} {args.username!r} (pseudonym A{account_id:03d})')
        elif args.command == 'reset-password':
            try:
                set_password(conn, _account_id(conn, args.username), _password(args))
            except ValueError as error:
                raise SystemExit(str(error)) from error
            print('Password changed; existing sessions ended')
        elif args.command == 'set-role':
            conn.execute('UPDATE annotators SET role = ? WHERE id = ?',
                         (args.role, _account_id(conn, args.username)))
            print(f'{args.username!r} is now {args.role}')
        elif args.command in ('deactivate', 'activate'):
            set_active(conn, _account_id(conn, args.username), args.command == 'activate')
            print(f'{args.username!r} {args.command}d')
        elif args.command == 'list-users':
            for row in conn.execute('SELECT username, role, pseudonym, is_active, last_login_at FROM annotators'
                                    ' ORDER BY id'):
                state = 'active' if row['is_active'] else 'inactive'
                print(f"{row['pseudonym'] or '-':6} {row['username']:24} {row['role']:10} {state:9}"
                      f" last sign-in {row['last_login_at'] or 'never'}")
        elif args.command == 'backup':
            Path(args.to).parent.mkdir(parents=True, exist_ok=True)
            target = sqlite3.connect(args.to)
            try:
                conn.backup(target)
            finally:
                target.close()
            print(f'Backed up to {args.to}')
    finally:
        conn.close()


if __name__ == '__main__':
    main()
