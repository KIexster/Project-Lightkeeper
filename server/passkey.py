"""What a player's own computer makes of his password (docs/players.md). The password itself never leaves it. This file needs nothing else of the server."""
import hashlib
import unicodedata

SHORTEST = 10
# OWASP's advice for scrypt: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html (128 MB and a quarter of a second)
COST = {"n": 1 << 17, "r": 8, "p": 1, "maxmem": 1 << 28, "dklen": 32}


def wrong(name, password):
    """Why this password cannot be taken for a new account, as a text for the player, or None."""
    if len(password) < SHORTEST:
        return f"Please use at least {SHORTEST} characters."
    if len(set(password)) < 5 or name.lower() in password.lower() and len(password) - len(name) < 6:
        return "This password is too easy to guess."
    return None


def make(name, password, fingerprint):
    """64 hex digits. They are different for each name and each host, so no host can use them somewhere else. fingerprint: of the public key that the host
    has just proved to have (TLS), and never something that he only says: else a bad one would get what is valid at another."""
    salt = hashlib.sha256(f"lightkeeper\0{name.lower()}\0{fingerprint}".encode()).digest()
    return hashlib.scrypt(unicodedata.normalize("NFKC", password).encode(), salt=salt, **COST).hex()
