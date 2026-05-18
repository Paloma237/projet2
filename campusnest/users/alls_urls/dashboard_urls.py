from django.urls import path
from btp_sentinel.users.views.dashboard_views import DashboardView, WelcomePageView,PostLoginHandlerView, JalonsView
from btp_sentinel.users.views.dashboard_views import DashboardView, WelcomePageView,PostLoginHandlerView
from btp_sentinel.users.views.invitation import InvitationCreateView, UserSearchView

from btp_sentinel.users.views.dashboard_views import DashboardView
from btp_sentinel.users.views.dashboard_views import PostLoginHandlerView
from btp_sentinel.users.views.dashboard_views import WelcomePageView
from btp_sentinel.users.views.invitation import InvitationCreateView
from btp_sentinel.users.views.invitation import UserSearchView

app_name = "dashboard"

urlpatterns = [
    path("tableau-de-bord-projet/", PostLoginHandlerView.as_view(), name="post_login_handler"),
    # dashboard
    path("tableau-de-bord/<slug:slug>/", DashboardView.as_view(), name="dashboard"),
    path("tableau-de-bord/<slug:slug>/inviter/", InvitationCreateView.as_view(), name="invitation_create"),

    path("bienvenue/", WelcomePageView.as_view(), name="welcome_page"),
   path('flow-chef/jalons/', JalonsView.as_view(), name='jalons'),
    path("recherche-utilisateurs/", UserSearchView.as_view(), name="user_search"),
]