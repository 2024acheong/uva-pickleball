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
admin.site.register(MessageThread)
admin.site.register(Message)
admin.site.register(Announcement)


# This is to organize the admin interface for Announcements, but it is currently commented out to avoid issues with the image field which was removed. It can be re-enabled and updated if the image field is added back in the future.
"""class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'pinned', 'published_at', 'season')
    list_filter = ('category', 'pinned', 'season', 'published_at')
    search_fields = ('title', 'body')
    fieldsets = (
        ('Content', {
            'fields': ('title', 'body')
        }),
        ('Settings', {
            'fields': ('season', 'category', 'visibility', 'pinned', 'published_at')
        }),
        ('Metadata', {
            'fields': ('created_by',),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('created_by',)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)"""