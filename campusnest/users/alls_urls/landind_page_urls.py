from django.urls import path
from btp_sentinel.users.views.landing_page import LandingPageView

app_name = "home"

urlpatterns = [
    path("", LandingPageView.as_view(), name="landing_page"),
]