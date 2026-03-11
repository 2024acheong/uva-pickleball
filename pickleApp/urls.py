from django.urls import path
from . import views

appName = "pickleApp"
urlpatterns = [
    path('', views.login, name='login'),
]
