from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
 
urlpatterns = [
    path('sign-in/', views.sign_in, name='sign_in'),
    path('sign-out/', views.sign_out, name='sign_out'),
    path('auth-receiver/', views.auth_receiver, name='auth_receiver'),
    path('profile/', views.profile, name='profile'),
    path("", views.home, name="home")
]