from django.urls import path

from accounts import views

app_name = "accounts"

# All account-related web addresses (login, profile, admin tools).
urlpatterns = [
    path("login/", views.EmailLoginView.as_view(), name="login"),
    path("logout/", views.EmailLogoutView.as_view(), name="logout"),
    path("profile/", views.profile, name="profile"),
    path(
        "register/",
        views.NoPublicSignupView.as_view(),
        name="register_blocked",
    ),
    path(
        "admin/provision-user/",
        views.provision_user,
        name="provision_user",
    ),
    path(
        "admin/staff/",
        views.staff_directory,
        name="staff_directory",
    ),
]
