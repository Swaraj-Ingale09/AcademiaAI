import logging
import time
from base64 import urlsafe_b64decode
from typing import Any

import jwt
import requests
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger("apps")

LTI_CACHE_PREFIX = "lti_credentials:"
LTI_CACHE_TIMEOUT = 86400  # 24 hours


class LTIService:
    """LTI 1.3 service for validating launches and posting scores."""

    def __init__(self):
        self._jwks_cache: dict[str, Any] = {}

    def register_client(self, client_id: str, client_secret: str, issuer: str):
        cache_key = f"{LTI_CACHE_PREFIX}{client_id}"
        cache.set(cache_key, {
            "client_id": client_id,
            "client_secret": client_secret,
            "issuer": issuer,
        }, LTI_CACHE_TIMEOUT)

    def get_credentials(self, client_id: str) -> dict | None:
        cache_key = f"{LTI_CACHE_PREFIX}{client_id}"
        return cache.get(cache_key)

    def validate_launch_request(
        self,
        request_data: dict,
        client_id: str,
        deployment_id: str,
    ) -> dict:
        id_token = request_data.get("id_token")
        if not id_token:
            raise ValueError("Missing id_token in request")

        header = jwt.get_unverified_header(id_token)
        kid = header.get("kid")
        if not kid:
            raise ValueError("Missing kid in JWT header")

        unverified_claims = jwt.decode(id_token, options={"verify_signature": False})
        issuer = unverified_claims.get("iss")
        if not issuer:
            raise ValueError("Missing issuer in JWT claims")

        public_key = self._fetch_public_key(issuer, kid)

        try:
            claims = jwt.decode(
                id_token,
                public_key,
                algorithms=["RS256", "RS384", "RS512"],
                audience=client_id,
                options={
                    "require": ["exp", "iss", "sub", "aud"],
                    "verify_exp": True,
                    "verify_aud": True,
                    "verify_iss": True,
                },
                issuer=issuer,
            )
        except jwt.ExpiredSignatureError:
            raise ValueError("LTI token has expired")
        except jwt.InvalidAudienceError:
            raise ValueError("Invalid audience in LTI token")
        except jwt.InvalidIssuerError:
            raise ValueError("Invalid issuer in LTI token")
        except jwt.DecodeError as e:
            raise ValueError(f"Failed to decode LTI token: {e}")

        token_deployment_id = (
            claims.get("https://purl.imsglobal.org/spec/lti/claim/deployment_id")
        )
        if token_deployment_id != deployment_id:
            raise ValueError(
                f"Deployment ID mismatch: expected {deployment_id}, got {token_deployment_id}"
            )

        message_type = claims.get(
            "https://purl.imsglobal.org/spec/lti/claim/message_type"
        )
        if message_type != "LtiResourceLinkRequest":
            raise ValueError(f"Unsupported message type: {message_type}")

        version = claims.get("https://purl.imsglobal.org/spec/lti/claim/version")
        if version != "1.3.0":
            raise ValueError(f"Unsupported LTI version: {version}")

        return claims

    def create_launch_response(self, user, resource_link_id: str) -> dict:
        now = int(time.time())
        return {
            "user_id": user.id,
            "email": user.email,
            "username": user.username,
            "resource_link_id": resource_link_id,
            "launch_time": now,
            "redirect_url": f"/api/plagiarism/check/?lti=true&resource_link={resource_link_id}",
        }

    def generate_score(
        self,
        lineitem_id: str,
        user_id: str,
        score: float,
        timestamp: str | None = None,
    ) -> dict:
        now = timestamp or timezone.now().isoformat()
        return {
            "timestamp": now,
            "scoreGiven": min(max(score, 0.0), 1.0),
            "scoreMaximum": 1.0,
            "activityProgress": "Completed",
            "gradingProgress": "FullyGraded",
            "userId": user_id,
            "comment": "AcademiaAI plagiarism check score",
        }

    def post_score_to_lms(
        self,
        score_url: str,
        score_payload: dict,
        access_token: str,
    ) -> dict:
        response = requests.post(
            score_url,
            json=score_payload,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/vnd.ims.lis.v1.score+json",
            },
            timeout=10,
        )
        response.raise_for_status()
        return response.json() if response.content else {}

    def _fetch_public_key(self, issuer: str, kid: str):
        cache_key = f"lti_jwks:{issuer}:{kid}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        well_known_url = f"{issuer}/.well-known/openid-configuration"
        try:
            resp = requests.get(well_known_url, timeout=5)
            resp.raise_for_status()
            config = resp.json()
            jwks_uri = config.get("jwks_uri")
            if not jwks_uri:
                raise ValueError(f"No jwks_uri in config for {issuer}")
        except requests.RequestException as e:
            raise ValueError(f"Failed to fetch OIDC config from {issuer}: {e}")

        try:
            jwks_resp = requests.get(jwks_uri, timeout=5)
            jwks_resp.raise_for_status()
            jwks = jwks_resp.json()
        except requests.RequestException as e:
            raise ValueError(f"Failed to fetch JWKS from {jwks_uri}: {e}")

        for key_data in jwks.get("keys", []):
            if key_data.get("kid") == kid:
                from jwt.algorithms import RSAAlgorithm

                public_key = RSAAlgorithm.from_jwk(key_data)
                cache.set(cache_key, public_key, LTI_CACHE_TIMEOUT)
                return public_key

        raise ValueError(f"Public key not found for kid={kid} in JWKS from {issuer}")
