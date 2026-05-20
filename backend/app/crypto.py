"""
影刀账号密码加密模块
"""
import base64
import hashlib

from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_v1_5, AES
from Crypto.Util.Padding import pad, unpad

RSA_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCte0XfPY9GUpQ3ZasH1kVbDhRwyRAqWSeyxj290OqFHtyiZ+5SQjrEr79mk0hcZqV03fb5oYf385E3gopSERIKxVQyGoloNeDgyLu7rHHWMPo8KPDpUBlpRpHlGMgBNzJZ2BI6p7LvGAhCoA7XRuetyTlAW6EbSXBpSu1sNGBhkQIDAQAB
-----END PUBLIC KEY-----"""


def encrypt_password(plaintext: str) -> str:
    """RSA公钥加密密码（用于影刀API传输）"""
    if len(plaintext.encode("utf-8")) > 117:
        raise ValueError("密码长度超过RSA加密限制（最大117字节）")

    key = RSA.import_key(RSA_PUBLIC_KEY.strip())
    cipher = PKCS1_v1_5.new(key)
    encrypted = cipher.encrypt(plaintext.encode("utf-8"))
    return base64.b64encode(encrypted).decode("utf-8")


def _get_aes_cipher(secret_key: str):
    key = hashlib.sha256(secret_key.encode()).digest()
    return AES.new(key, AES.MODE_ECB)


def encrypt_storage(plaintext: str, secret_key: str) -> str:
    """AES加密密码用于数据库存储"""
    cipher = _get_aes_cipher(secret_key)
    padded = pad(plaintext.encode(), 16)
    encrypted = cipher.encrypt(padded)
    return "AES:" + base64.b64encode(encrypted).decode()


def decrypt_storage(encrypted_str: str, secret_key: str) -> str:
    """AES解密从数据库读取的密码"""
    if encrypted_str.startswith("AES:"):
        encrypted_str = encrypted_str[4:]
    cipher = _get_aes_cipher(secret_key)
    encrypted = base64.b64decode(encrypted_str)
    decrypted = unpad(cipher.decrypt(encrypted), 16)
    return decrypted.decode()
