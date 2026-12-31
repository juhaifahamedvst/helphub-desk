"""A pass for each step: who may do what, at which counter, for which ticket and customer.

A pass is signed. The desk signs passes for looking and proposing. Only the door, where people log
in, signs passes for paying. A counter knows both public keys, so it can check a pass, but not
make one.
"""

import base64
import time
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.mcpserver.exceptions import ToolError

from desk.settings import settings

MAY_SIGN = {  # what a pass of each signer can allow at most, whatever is written on it
    "desk": {"tickets:read", "manual:read", "bills:read", "refunds:propose"},
    "door": {"refunds:pay"},
}
MINUTES = 60


def make(
    signer: str, counter: str, who: str, ticket: int, account: str, scope: str,
    seconds: int = 5 * MINUTES, **more: Any,
) -> str:  # fmt: skip
    secret = getattr(settings(), f"{signer}_private").get_secret_value()
    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(secret))
    now = int(time.time())
    claims = {"iss": signer, "sub": who, "aud": settings().url(counter), "iat": now}
    claims |= {"exp": now + seconds, "ticket": ticket, "account": account, "scope": scope}
    return jwt.encode(claims | more, key, algorithm="EdDSA")


class Lock(TokenVerifier):
    """The lock on one counter: is this pass real, still good, and made for *this* counter?"""

    def __init__(self, counter: str) -> None:
        self.here = settings().url(counter)
        self.keys = {
            signer: Ed25519PublicKey.from_public_bytes(
                base64.b64decode(getattr(settings(), f"{signer}_public"))
            )
            for signer in MAY_SIGN
        }

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            signer = jwt.decode(token, options={"verify_signature": False})["iss"]
            claims = jwt.decode(
                token,
                self.keys[signer],
                algorithms=["EdDSA"],
                audience=self.here,
                options={"require": ["exp", "sub", "ticket", "account", "scope"]},
            )
        except jwt.PyJWTError, KeyError, TypeError:
            return None  # 401. The door doesn't explain why
        allowed = MAY_SIGN[signer] & set(claims["scope"].split())
        return AccessToken(
            token=token,
            client_id=signer,
            subject=claims["sub"],
            scopes=sorted(allowed),
            expires_at=claims["exp"],
            resource=self.here,
            claims=claims,
        )


def caller(scope: str) -> dict[str, Any]:
    """The words on the pass, if it allows this. The account comes from here, never from a model."""
    token = get_access_token()
    if token is None or token.claims is None or scope not in token.scopes:
        raise ToolError(f"This pass doesn't allow {scope}.")
    return token.claims
