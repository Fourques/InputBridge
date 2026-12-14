"""Create one development-only identity in the current macOS login keychain."""
import argparse
import datetime
from pathlib import Path
import subprocess
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as enc
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

from mac_sign import LOCAL_NAME, output, select_local


def certificate(name):
    private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    usage = x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=False,
                          data_encipherment=False, key_agreement=False, key_cert_sign=False,
                          crl_sign=False, encipher_only=None, decipher_only=None)
    cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
            .public_key(private.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(usage, critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CODE_SIGNING]), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(private.public_key()), critical=False)
            .sign(private, hashes.SHA256()))
    return private, cert


def install(keychain, name):
    private, cert = certificate(name)
    # Pipe the key to Security in memory. Never store a PEM or pass a password on the command line.
    pem = private.private_bytes(enc.Encoding.PEM, enc.PrivateFormat.TraditionalOpenSSL, enc.NoEncryption())
    subprocess.run(['/usr/bin/security', 'import', '/dev/stdin', '-k', keychain, '-f', 'pemseq',
                    '-x', '-T', '/usr/bin/codesign'], input=pem + cert.public_bytes(enc.Encoding.PEM), check=True)
    return cert.fingerprint(hashes.SHA1()).hex().upper()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--create', action='store_true', required=True,
                        help='Create a new non-exportable local key for codesign')
    parser.parse_args()
    if sys.platform != 'darwin':
        parser.error('Requires macOS')
    login = Path.home() / 'Library/Keychains/login.keychain-db'
    if not login.is_file() or Path(output('security', 'default-keychain', '-d', 'user').strip().strip('"')) != login:
        parser.error('Expected the user login keychain as default')
    existing = subprocess.run(['security', 'find-certificate', '-c', LOCAL_NAME],
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if existing.returncode == 0:
        parser.error('An InputBridge certificate exists. Reuse its fingerprint. No replacement made.')
    if existing.returncode != 44:  # errSecItemNotFound
        parser.error('Cannot check for an existing certificate. No key generated.')
    fp = install(login, LOCAL_NAME)
    print('--mac-local-identity', select_local(fp))


if __name__ == '__main__':
    main()
