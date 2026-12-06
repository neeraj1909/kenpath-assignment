"""Google OIDC exchange for the optional, fictional-data demo login."""

import base64
import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx
from authlib.integrations.httpx_client import AsyncOAuth2Client
from joserfc import jwt
from joserfc.jwk import KeySet

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
COOKIE = "namantaran_google_transaction"
LIFETIME = 300
LIMIT = 256
TRANSACTIONS = {}


def config():
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    redirect = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
    try:
        url = urlsplit(redirect)
        origin = f"{url.scheme}://{url.netloc}"
        allowed = os.getenv("APP_ALLOWED_ORIGIN", "").rstrip("/")
        valid_scheme = url.scheme == "https" or (
            url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
        )
        valid = (
            client_id
            and secret
            and valid_scheme
            and url.hostname
            and not url.username
            and not url.password
            and url.path == "/auth/google/callback"
            and not url.query
            and not url.fragment
            and (not allowed or allowed == origin)
            and (url.scheme != "https" or os.getenv("APP_COOKIE_SECURE") == "1")
        )
    except ValueError:
        valid = False
    return (client_id, secret, redirect) if valid else None


def start():
    settings = config()
    if not settings:
        return None
    now = time.monotonic()
    for key, entry in list(TRANSACTIONS.items()):
        if entry["expires"] <= now:
            TRANSACTIONS.pop(key, None)
    if len(TRANSACTIONS) >= LIMIT:
        # Bound unauthenticated starts without leaving login unavailable for the
        # full transaction lifetime when abandoned starts fill the table.
        TRANSACTIONS.pop(next(iter(TRANSACTIONS)))
    browser = secrets.token_urlsafe(32)
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    TRANSACTIONS[browser] = {
        "state": state,
        "nonce": nonce,
        "verifier": verifier,
        "expires": now + LIFETIME,
    }
    url = (
        AUTHORIZE_URL
        + "?"
        + urlencode(
            {
                "client_id": settings[0],
                "redirect_uri": settings[2],
                "response_type": "code",
                "scope": "openid email",
                "state": state,
                "nonce": nonce,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
    )
    return browser, url


def consume(browser, state):
    entry = TRANSACTIONS.pop(browser, None) if browser else None
    if not entry or entry["expires"] <= time.monotonic() or not isinstance(state, str):
        return None
    if not hmac.compare_digest(entry["state"], state):
        return None
    return entry


async def exchange(code, entry):
    settings = config()
    if not settings or not code or len(code) > 4096:
        return None
    try:
        async with AsyncOAuth2Client(
            settings[0],
            settings[1],
            redirect_uri=settings[2],
            timeout=15,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            token = await client.fetch_token(
                TOKEN_URL, code=code, code_verifier=entry["verifier"]
            )
        async with httpx.AsyncClient(
            timeout=15, trust_env=False, follow_redirects=False
        ) as client:
            response = await client.get(KEYS_URL)
            response.raise_for_status()
            keys = KeySet.import_key_set(response.json())
        id_token = token.get("id_token")
        if not isinstance(id_token, str) or len(id_token) > 16384:
            return None
        return validate_token(id_token, keys, settings[0], entry["nonce"])
    except Exception:
        # Authentication failures are deliberately generic; never log tokens.
        return None


def validate_token(id_token, keys, client_id, nonce):
    """Verify the signed Google ID token without retaining its identity."""
    try:
        claims = jwt.decode(id_token, keys, algorithms=["RS256"]).claims
        jwt.JWTClaimsRegistry(
            iss={
                "essential": True,
                "values": ["https://accounts.google.com", "accounts.google.com"],
            },
            aud={"essential": True, "value": client_id},
            exp={"essential": True},
            iat={"essential": True},
            sub={"essential": True},
        ).validate(claims)
        sub, audience = claims.get("sub"), claims.get("aud")
        if (
            not isinstance(sub, str)
            or not sub.isascii()
            or not sub.isdigit()
            or len(sub) > 255
            or not isinstance(claims.get("nonce"), str)
            or not hmac.compare_digest(claims["nonce"], nonce)
            or (
                isinstance(audience, list)
                and len(audience) > 1
                and claims.get("azp") != client_id
            )
        ):
            return None
        return True
    except Exception:
        return None
