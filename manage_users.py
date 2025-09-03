# manage_users.py
import argparse
from modules.database_handler import add_user

def main():
    parser = argparse.ArgumentParser(description="Kelola pengguna di database MongoDB.")
    parser.add_argument('command', choices=['adduser'], help="Perintah yang akan dijalankan.")
    parser.add_argument('--username', '-u', required=True, help="Username untuk pengguna baru.")
    parser.add_argument('--password', '-p', required=True, help="Password untuk pengguna baru.")
    parser.add_argument('--role', '-r', default='user', help="Peran pengguna (contoh: user, admin).")

    args = parser.parse_args()

    if args.command == 'adduser':
        add_user(args.username, args.password, args.role)

if __name__ == '__main__':
    main()