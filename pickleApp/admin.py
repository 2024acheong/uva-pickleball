from django.contrib import admin
from .models import *
# Register your models here.
admin.site.register(Profile)
admin.site.register(Role)
admin.site.register(UserRole)
admin.site.register(Season)
admin.site.register(Membership)
admin.site.register(Location)
admin.site.register(Event)
admin.site.register(EventRSVP)
admin.site.register(Announcement)
admin.site.register(MessageThread)
admin.site.register(Message)