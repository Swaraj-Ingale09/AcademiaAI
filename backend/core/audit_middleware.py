import logging

from django.http import HttpRequest

from core.audit import log_action

logger = logging.getLogger("apps")


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest):
        request.log_audit = self._log_audit
        response = self.get_response(request)
        return response

    def _log_audit(self, user, action, resource_type="", resource_id=None, details=None):
        log_action(
            user=user,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request=None,
            details=details,
        )
