from django.urls import path
from .views import LTILaunchView, LTICallbackView

urlpatterns = [
    path("launch/", LTILaunchView.as_view(), name="lti-launch"),
    path("callback/", LTICallbackView.as_view(), name="lti-callback"),
]
