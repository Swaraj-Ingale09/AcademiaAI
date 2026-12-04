import logging
import uuid

from django.contrib.auth import get_user_model
from django.http import HttpResponseRedirect
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LTIDeployment, LTIScore
from services.lti_service import LTIService

logger = logging.getLogger("apps")
User = get_user_model()


class LTILaunchView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        state = request.data.get("state")
        if not state:
            return Response(
                {"error": "Missing state parameter"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        id_token = request.data.get("id_token")
        if not id_token:
            return Response(
                {"error": "Missing id_token"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        client_id = request.data.get("client_id", "")
        deployment_id = request.data.get("deployment_id", "")

        if not client_id or not deployment_id:
            return Response(
                {"error": "Missing client_id or deployment_id"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        deployment = LTIDeployment.objects.filter(
            client_id=client_id,
            deployment_id=deployment_id,
            active=True,
        ).first()

        if not deployment:
            return Response(
                {"error": "Unknown LTI deployment"},
                status=status.HTTP_403_FORBIDDEN,
            )

        lti = LTIService()
        try:
            claims = lti.validate_launch_request(request.data, client_id, deployment_id)
        except ValueError as e:
            logger.warning(f"LTI launch validation failed: {e}")
            return Response(
                {"error": f"Launch validation failed: {e}"},
                status=status.HTTP_403_FORBIDDEN,
            )

        sub = claims.get("sub")
        email = claims.get("email", "")
        name = claims.get("name", "")

        resource_link = claims.get(
            "https://purl.imsglobal.org/spec/lti/claim/resource_link", {}
        )
        resource_link_id = resource_link.get("id", str(uuid.uuid4()))

        user = self._get_or_create_user(sub, email, name)

        response_data = lti.create_launch_response(user, resource_link_id)

        redirect_url = response_data["redirect_url"]
        separator = "&" if "?" in redirect_url else "?"
        redirect_url += f"{separator}lti_user={user.id}&state={state}"

        return HttpResponseRedirect(redirect_url)

    def _get_or_create_user(self, sub: str, email: str, name: str):
        cache_key = f"lti_user_sub:{sub}"
        from django.core.cache import cache

        cached_user_id = cache.get(cache_key)
        if cached_user_id:
            try:
                return User.objects.get(id=cached_user_id)
            except User.DoesNotExist:
                pass

        if email:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": f"lti_{sub[:8]}",
                    "first_name": name.split()[0] if name else "",
                    "last_name": " ".join(name.split()[1:]) if name and len(name.split()) > 1 else "",
                    "email_verified": True,
                },
            )
        else:
            user = User.objects.create(
                username=f"lti_{sub[:12]}",
                email=f"lti_{sub[:12]}@lti.local",
                email_verified=True,
            )

        cache.set(cache_key, user.id, 86400)
        return user


class LTICallbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        deployment_id = request.data.get("deployment_id")
        user_id = request.data.get("user_id")
        lineitem_id = request.data.get("lineitem_id")
        score_value = request.data.get("score")

        if not all([deployment_id, user_id, lineitem_id, score_value]):
            return Response(
                {"error": "Missing required fields"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            score_value = float(score_value)
        except (TypeError, ValueError):
            return Response(
                {"error": "Invalid score value"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not (0.0 <= score_value <= 1.0):
            return Response(
                {"error": "Score must be between 0.0 and 1.0"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        deployment = LTIDeployment.objects.filter(
            deployment_id=deployment_id,
            active=True,
        ).first()

        if not deployment:
            return Response(
                {"error": "Unknown deployment"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {"error": "User not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        lti = LTIService()
        score_payload = lti.generate_score(lineitem_id, str(user_id), score_value)

        score_record = LTIScore.objects.create(
            deployment=deployment,
            user=user,
            lineitem_id=lineitem_id,
            score_value=score_value,
            comment=request.data.get("comment", ""),
            resource_link_id=request.data.get("resource_link_id", ""),
            status="pending",
        )

        return Response(
            {
                "id": score_record.id,
                "status": "pending",
                "score_payload": score_payload,
                "lineitem_id": lineitem_id,
                "user_id": user_id,
            },
            status=status.HTTP_202_ACCEPTED,
        )
