"""Convert the GitHub environment key to an Android keystore on a disposable runner."""
import base64
import os
import hashlib
from datetime import datetime, timezone
from pathlib import Path
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

def make_keystore(der, expected, password):
    key = ser.load_der_private_key(der, password=None)
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < 3072:
        raise ValueError('Expected the Android RSA key')
    spki = key.public_key().public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)
    if hashlib.sha256(spki).hexdigest() != expected:
        raise ValueError('Android signing identity changed. Refusing to sign.')
    # The Android update identity is the entire certificate. Keep all fields stable.
    name = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, 'All Wallpeper Project'),
        x509.NameAttribute(NameOID.COMMON_NAME, 'All Wallpeper'),
    ])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key())
            .serial_number(int.from_bytes(hashlib.sha256(spki).digest()[:16], 'big'))
            .not_valid_before(datetime(2026, 1, 1, tzinfo=timezone.utc))
            .not_valid_after(datetime(2066, 1, 1, tzinfo=timezone.utc))
            .sign(key, hashes.SHA256()))
    print('Android certificate SHA-256:', cert.fingerprint(hashes.SHA256()).hex())
    return pkcs12.serialize_key_and_certificates(
        b'wallpeper', key, cert, None, ser.BestAvailableEncryption(password))

if __name__ == '__main__':
    folder = Path(sys.argv[1])
    key_bytes = base64.b64decode(os.environ.pop('ANDROID_KEY_B64'), validate=True)
    expected = Path('native/android/spki.sha256').read_text().strip()
    data = make_keystore(key_bytes, expected, os.environ['STORE_PASS'].encode())
    with (folder / 'app.p12').open('xb') as stream:
        stream.write(data)
