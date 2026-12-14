"""Explicit signing for local macOS packages. No Keychain changes."""
import datetime
import re
import subprocess
from pathlib import Path


def output(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT)


def select_identity(value):
    if not value:
        raise ValueError('Specify the SHA-1 fingerprint of a signing identity')
    value = value.upper()
    if not re.fullmatch('[0-9A-F]{40}', value):
        raise ValueError('Expected a 40-character signing identity fingerprint')
    report = output('security', 'find-identity', '-v', '-p', 'codesigning')
    for line in report.splitlines():
        match = re.search(r'\b([0-9A-F]{40}) "(Apple Development|Developer ID Application): .+"', line)
        if match and match[1] == value:
            return value
    raise ValueError('Selected Apple signing identity is unavailable. Refusing ad hoc fallback.')


LOCAL_NAME = 'InputBridge Local Signing'
PARTS = ('', 'Contents/Frameworks/engine/inputbridge-core',
         'Contents/Frameworks/engine/inputbridge-drag-macos')


def select_local(value):
    """Pin the exact self-signed leaf, without requiring a system trust override."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    fp = (value or '').upper()
    if not re.fullmatch('[0-9A-F]{40}', fp):
        raise ValueError('Specify the local signing certificate fingerprint')
    identities = output('security', 'find-identity', '-p', 'codesigning')
    if not re.search(r'\b' + fp + ' "' + re.escape(LOCAL_NAME) + '"', identities):
        raise ValueError('Local signing identity unavailable. Refusing ad hoc fallback.')
    pem = output('security', 'find-certificate', '-a', '-c', LOCAL_NAME, '-p')
    now = datetime.datetime.now(datetime.timezone.utc)
    for cert in x509.load_pem_x509_certificates(pem.encode()):
        if cert.fingerprint(hashes.SHA1()).hex().upper() != fp:
            continue
        cert.verify_directly_issued_by(cert)
        ext = cert.extensions.get_extension_for_class
        if (cert.subject == x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, LOCAL_NAME)])
                and not ext(x509.BasicConstraints).value.ca
                and list(ext(x509.ExtendedKeyUsage).value) == [ExtendedKeyUsageOID.CODE_SIGNING]
                and cert.not_valid_before_utc <= now < cert.not_valid_after_utc):
            return fp
    raise ValueError('Local certificate is invalid or expired')


def details(path):
    text = output('codesign', '-dv', '--verbose=4', str(path))
    values = dict(line.split('=', 1) for line in text.splitlines() if '=' in line)
    team = values.get('TeamIdentifier', '')
    if not re.fullmatch('[A-Z0-9]{10}', team) or values.get('Signature') == 'adhoc':
        raise ValueError(f'No stable Apple signing team for {path}')
    return values['Identifier'], team


def verify_requirement(path, expression):
    # Without '=' codesign interprets the requirement text as a file name.
    subprocess.run(['codesign', '--verify', '--strict', '-R', '=' + expression, str(path)],
                   check=True, stderr=subprocess.PIPE)


def local_requirement(relative, fp):
    identifier = Path(relative).name if relative else 'org.inputbridge.desktop'
    return f'identifier "{identifier}" and certificate leaf = H"{fp}"'


def verify_upgrade(previous, app, local=None):
    for relative in PARTS:
        old, new = Path(previous) / relative, Path(app) / relative
        if local:
            verify_requirement(old, local_requirement(relative, local))
            verify_requirement(new, local_requirement(relative, local))
        elif details(old) != details(new):
            raise ValueError(f'Signing team or identifier changed for {relative or "app"}')
        requirements = output('codesign', '-dr', '-', str(old))
        expression = next((s.partition('=>')[2].strip() for s in requirements.splitlines()
                           if s.startswith('designated =>')), '')
        if not expression:
            raise ValueError('Cannot compare designated requirements')
        verify_requirement(new, expression)


def seal(app, identity=None, previous=None, local=None):
    if local is not None:
        if identity is not None:
            raise ValueError('Choose exactly one signing mode')
        fp = select_local(local)
        # Development only. Keep bundled libraries signed by the freezer.
        for relative in reversed(PARTS):
            identifier = Path(relative).name if relative else 'org.inputbridge.desktop'
            subprocess.run(['codesign', '--force', '--sign', fp, '--timestamp=none',
                            '--identifier', identifier, str(app / relative)], check=True)
            verify_requirement(app / relative, local_requirement(relative, fp))
        subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
        if previous:
            verify_upgrade(previous, app, local=fp)
        return
    parts = []
    if identity:
        engine = app / 'Contents/Frameworks/engine'
        helpers = [engine / name for name in ('inputbridge-core', 'inputbridge-drag-macos')]
        parts = sorted(p for p in engine.rglob('*.dylib') if not p.is_symlink()) + helpers
    elif previous:
        raise ValueError('Upgrade validation requires a signing identity')
    for path in [*parts, app]:
        options = ['--options', 'runtime', '--timestamp'] if identity else []
        subprocess.run(['codesign', '--force', '--sign', identity or '-', *options, str(path)], check=True)
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
    if identity:
        ident, team = details(app)
        if ident != 'org.inputbridge.desktop' or any(details(p)[1] != team for p in parts):
            raise ValueError('Unexpected bundle identifier or nested signing team')
    if previous:
        verify_upgrade(previous, app)
