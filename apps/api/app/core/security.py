import base64
import hashlib
import re
import secrets


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    """Tokens are 256 random bits, so a plain SHA-256 is enough; slow hashes are for passwords."""
    return hashlib.sha256(token.encode()).digest()


# region: own-path
def own_path(value: str) -> str:
    """Return the value when it is a page of this site, otherwise the home page. Stops redirects to other sites."""
    return value if re.fullmatch(r"/(?!/)[!-\[\]-~]{0,500}", value) else "/home"


# endregion: own-path


# region: pkce
def pkce_challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


# endregion: pkce
