from django.db import models
import uuid
from django.contrib.auth.models import User

# Create your models here.
# This is going to be based off the diagram i sent to the discord server

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, blank=True)
    grad_year = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Role(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "role")


class Season(models.Model):
    name = models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Membership(models.Model):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("pending", "Pending")
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    season = models.ForeignKey(Season, on_delete=models.CASCADE)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    joined_at = models.DateTimeField(auto_now_add=True)

    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ("user", "season")


class Location(models.Model):
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=255)
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Event(models.Model):
    EVENT_TYPES = [
        ("practice", "Practice"),
        ("tournament", "Tournament"),
        ("social", "Social"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    season = models.ForeignKey(Season, on_delete=models.CASCADE)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    event_type = models.CharField(max_length=50, choices=EVENT_TYPES)

    location = models.ForeignKey(Location, on_delete=models.SET_NULL, null=True)

    start_time = models.DateTimeField()
    end_time = models.DateTimeField()

    capacity = models.IntegerField(null=True, blank=True)


class EventRSVP(models.Model):
    RSVP_STATUS = [
        ("yes", "Yes"),
        ("no", "No"),
        ("maybe", "Maybe")
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    status = models.CharField(max_length=10, choices=RSVP_STATUS)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("event", "user")


class Announcement(models.Model):
    VISIBILITY_CHOICES = [
        ("public", "Public"),
        ("members", "Members Only"),
        ("staff", "Staff Only")
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    season = models.ForeignKey(Season, on_delete=models.CASCADE)

    title = models.CharField(max_length=200)
    body = models.TextField()

    visibility = models.CharField(max_length=20, choices=VISIBILITY_CHOICES)

    pinned = models.BooleanField(default=False)

    published_at = models.DateTimeField()

    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)