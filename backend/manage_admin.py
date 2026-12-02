import argparse
from getpass import getpass
from backend.detector.admin import provision_admin
from backend.detector.auth import Auth

def main():
    parser = argparse.ArgumentParser(description='Create a new admin account from a trusted local terminal.')
    parser.add_argument('--email', required=True)
    args = parser.parse_args()
    password = getpass('New admin password (12–128 characters): ')
    confirmation = getpass('Confirm password: ')
    if password != confirmation:
        parser.exit(1, 'Passwords do not match. No account created.\n')
    try:
        provision_admin(Auth(), args.email, password)
    except ValueError as exc:
        parser.exit(1, f'{exc}\n')
    print('Admin account created. Log in through the application.')

if __name__ == '__main__':
    main()
