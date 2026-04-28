from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin

urlpatterns = [
    path('sign-in/', views.sign_in, name='sign_in'),
    path('sign-out/', views.sign_out, name='sign_out'),
    path('auth-receiver/', views.auth_receiver, name='auth_receiver'),
    path('profile/', views.profile, name='profile'),
    path("", views.home, name="home"),

    # ── Nav pages ──────────────────────────────────────────────
    # To add a new page: add a path() here, a view below, and a
    # template that starts with {% extends 'pickleApp/base.html' %}
    # ───────────────────────────────────────────────────────────
    path('events/', views.events, name='events'),
    path('events/signup/<uuid:event_id>/', views.event_signup, name='event_signup'),
    # ── Messaging ───────────────────────────────────────────────
    path('messages/', views.messaging_home, name='messaging_home'),
    path('messages/thread/<int:thread_id>/', views.thread_view, name='thread_view'),
    path('messages/thread/<int:thread_id>/fetch_new_messages/', views.fetch_new_messages, name='fetch_new_messages'),
    path('messages/thread/<int:thread_id>/send_message/', views.send_message, name='send_message'),
    #path('dev-login/', views.dev_login, name='dev_login'),
    path('messages/search-users/', views.search_users, name='search_users'),
    path('messages/create-thread/', views.create_thread, name='create_thread'),
    path('execHome/', views.execHome, name="execHome"),
    path('manage-roles/', views.manage_roles, name='manage_roles'),
    path('events/create/', views.create_event, name='create_event'),
    path('events/edit/<uuid:event_id>/', views.edit_event, name='edit_event'),
    path('events/delete/<uuid:event_id>/', views.delete_event, name='delete_event'),
    path('announcements/', views.announcements_view, name='announcements_view'),
    path('announcements/create/', views.create_announcement, name='create_announcement'),
    path('announcements/edit/<uuid:announcement_id>/', views.edit_announcement, name='edit_announcement'),
    path('announcements/delete/<uuid:announcement_id>/', views.delete_announcement, name='delete_announcement'),
    path('announcements/pin/<uuid:announcement_id>/', views.pin_announcement, name='pin_announcement'),
    path('merch/', views.merch, name='merch'),
    path('join_club/', views.join_club, name='join_club'),
    path('join_club/remove/<int:email_id>/', views.remove_join_club_email, name='remove_join_club_email'),
    path('admin/', admin.site.urls),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)