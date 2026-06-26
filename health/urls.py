from django.urls import path

from health import views

app_name = "health"

# Health follow-ups and cross-sector referrals
urlpatterns = [
    path("follow-ups/", views.follow_up_list, name="follow_up_list"),
    path("referrals/", views.referrals_list, name="referrals_list"),
]
