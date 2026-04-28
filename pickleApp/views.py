import os

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from google.oauth2 import id_token
from google.auth.transport import requests
from django.contrib.auth import login, logout
from django.utils import timezone
from django.db import models, transaction
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from .models import MessageThread, Message, User, Profile, Announcement, Event, EventRSVP, UserRole, Role, Location, Season, JoinClubEmail
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from datetime import date
from PIL import Image
from io import BytesIO
from django.core.files.base import ContentFile
import time


# ── Role helpers ─────────────────────────────────────────────────────────────
# Three tiers:
#   User Administrator : is_superuser=True  → role management ONLY
#   Officer            : is_staff=True, is_superuser=False → events/announcements
#   Member             : is_staff=False → normal use

def is_user_admin(user):
    return user.is_authenticated and user.is_superuser

def is_officer(user):
    return user.is_authenticated and user.is_staff and not user.is_superuser

def is_officer_or_above(user):
    return user.is_authenticated and user.is_staff  # covers officer + user admin


def role_grants_staff(role_name):
    return role_name.lower() in ['officer', 'admin', 'administrator']


# ── Auth ──────────────────────────────────────────────────────────────────────

@csrf_exempt
def sign_in(request):
    return render(request, 'pickleApp/sign_in.html', {
        'login_uri': request.build_absolute_uri('/auth-receiver/')
    })


@csrf_exempt
def auth_receiver(request):
    token = request.POST['credential']
    try:
        user_data = id_token.verify_oauth2_token(
            token, requests.Request(), os.environ['GOOGLE_OAUTH_CLIENT_ID']
        )
    except ValueError:
        return HttpResponse(status=403)

    user, created = User.objects.get_or_create(email=user_data['email'])
    profile, _ = Profile.objects.get_or_create(user=user)
    if not profile.first_name:
        profile.first_name = user_data.get('given_name', '')
        profile.last_name  = user_data.get('family_name', '')
        profile.save()

    user.backend = 'django.contrib.auth.backends.ModelBackend'
    login(request, user)
    request.session['user_data'] = user_data
    return redirect('home')


def sign_out(request):
    request.session.pop('user_data', None)
    logout(request)
    return redirect('sign_in')


# ── Home: routes to the right dashboard by role ───────────────────────────────

def home(request):
    if not request.user.is_authenticated:
        return redirect('sign_in')

    # User Administrators go directly to role management — nothing else
    if is_user_admin(request.user):
        return redirect('manage_roles')

    announcements     = Announcement.objects.order_by('-pinned', '-published_at')[:10]
    events_registered = EventRSVP.objects.filter(user=request.user).count()
    context = {
        'announcements':     announcements,
        'events_registered': events_registered,
    }

    if is_officer(request.user):
        context['join_club_emails'] = JoinClubEmail.objects.all()
        return render(request, 'pickleApp/execHome.html', context)
    else:
        return render(request, 'pickleApp/home.html', context)

# ── Profile ───────────────────────────────────────────────────────────────────

@login_required
def profile(request):
    # User Administrators cannot maintain a profile
    if is_user_admin(request.user):
        return redirect('manage_roles')

    prof = get_object_or_404(Profile, user=request.user)

    if request.method == 'POST' and request.FILES.get('profile_picture'):
        try:
            uploaded_img = request.FILES['profile_picture']
            img = Image.open(uploaded_img)
            width, height = img.size
            min_side = min(width, height)
            left  = (width  - min_side) / 2
            top   = (height - min_side) / 2
            img   = img.crop((left, top, left + min_side, top + min_side))
            img   = img.resize((300, 300), Image.Resampling.LANCZOS)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=90)
            buf.seek(0)
            if prof.profile_picture:
                prof.profile_picture.delete(save=False)
            prof.profile_picture.save(
                f"user_{request.user.id}_{int(time.time())}.jpg",
                ContentFile(buf.read()),
                save=True,
            )
            prof.save()
            return redirect('profile')
        except Exception as e:
            print(f"Error processing image: {e}")
            return redirect('profile')

    prof.refresh_from_db()
    events_registered = EventRSVP.objects.filter(user=request.user).count()
    events_attended = EventRSVP.objects.filter(user=request.user, status='attended').count()

    if events_attended >= 10:
        skill_level = 'Advanced club player'
    elif events_attended >= 5:
        skill_level = 'Intermediate club player'
    elif events_attended >= 1:
        skill_level = 'Developing player'
    elif events_registered > 0:
        skill_level = 'Getting started (registered for events)'
    else:
        skill_level = 'New member (no events yet)'

    context = {
        'profile':           prof,
        'email':             request.user.email,
        'role':              'Officer' if is_officer(request.user) else 'Member',
        'events_registered': events_registered,
        'events_attended':   events_attended,
        'skill_level':       skill_level,
        'picture':           request.session.get('user_data', {}).get('picture', ''),
        'email_verified':    request.session.get('user_data', {}).get('email_verified', False),
    }
    return render(request, 'pickleApp/profile.html', context)


# ── Role Management (User Administrator ONLY) ─────────────────────────────────

@login_required
def manage_roles(request):
    # Only User Administrators may access this view
    if not is_user_admin(request.user):
        return redirect('home')

    # Never show other user admins in the list
    users = User.objects.filter(
        is_superuser=False
    ).prefetch_related('userrole_set__role')

    # Never allow assigning the User Administrator role via UI
    assignable_roles = Role.objects.exclude(name__iexact='user administrator')

    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        role_id = request.POST.get('role_id')
        action  = request.POST.get('action')  # 'add' or 'remove'

        target_user = get_object_or_404(User, id=user_id, is_superuser=False)
        role        = get_object_or_404(Role, id=role_id)

        # Hard block: never allow assigning the User Administrator role via UI
        if role.name.lower() in ['user administrator', 'user admin']:
            return redirect('manage_roles')

        if action == 'add':
            with transaction.atomic():
                UserRole.objects.filter(user=target_user).delete()
                UserRole.objects.create(user=target_user, role=role)
                target_user.is_staff = role_grants_staff(role.name)
                target_user.is_superuser = False  # never elevate to user admin via UI
                target_user.save(update_fields=['is_staff', 'is_superuser'])
        elif action == 'remove':
            with transaction.atomic():
                UserRole.objects.filter(user=target_user).delete()
                target_user.is_staff = False
                target_user.save(update_fields=['is_staff'])

        return redirect('manage_roles')

    return render(request, 'pickleApp/adminDash.html', {
        'users': users,
        'roles': assignable_roles,
    })


# ── Officer-only views ────────────────────────────────────────────────────────

def execHome(request):
    if not is_officer(request.user):
        return redirect('home')
    announcements = Announcement.objects.order_by('-published_at')[:5]
    return render(request, 'pickleApp/execHome.html', {
        'announcements':     announcements,
        'events_registered': EventRSVP.objects.filter(user=request.user).count(),
        'join_club_emails':  JoinClubEmail.objects.all(),
    })


@login_required
def create_event(request):
    if not is_officer(request.user):
        return redirect('events')
    if request.method == 'POST':
        from django.utils.dateparse import parse_datetime
        location_id = request.POST.get('location_id')
        location    = Location.objects.get(id=location_id) if location_id else None
        season = Season.objects.filter(is_active=True).first() or Season.objects.create(
            name='Default Season',
            start_date=date.today(),
            end_date=date(date.today().year, 12, 31),
            is_active=True,
        )
        Event.objects.create(
            title=request.POST.get('title'),
            description=request.POST.get('description', ''),
            event_type=request.POST.get('event_type'),
            start_time=parse_datetime(request.POST.get('start_time')),
            end_time=parse_datetime(request.POST.get('end_time')),
            capacity=request.POST.get('capacity') or None,
            location=location,
            season=season,
            created_by=request.user,
        )
    return redirect('events')


@login_required
def edit_event(request, event_id):
    if not is_officer(request.user):
        return redirect('events')
    event = get_object_or_404(Event, id=event_id)
    if request.method == 'POST':
        from django.utils.dateparse import parse_datetime
        location_id       = request.POST.get('location_id')
        event.title       = request.POST.get('title')
        event.description = request.POST.get('description', '')
        event.event_type  = request.POST.get('event_type')
        event.start_time  = parse_datetime(request.POST.get('start_time'))
        event.end_time    = parse_datetime(request.POST.get('end_time'))
        event.capacity    = request.POST.get('capacity') or None
        event.location    = Location.objects.get(id=location_id) if location_id else None
        event.save()
    return redirect('events')


@login_required
def delete_event(request, event_id):
    if not is_officer(request.user):
        return redirect('events')
    if request.method == 'POST':
        get_object_or_404(Event, id=event_id).delete()
    return redirect('events')


@login_required
def create_announcement(request):
    if not is_officer(request.user):
        return redirect('home')
    if request.method == 'POST':
        season = Season.objects.filter(is_active=True).first() or Season.objects.create(
            name='Default Season',
            start_date=date.today(),
            end_date=date(date.today().year, 12, 31),
            is_active=True,
        )
        Announcement.objects.create(
            title=request.POST.get('title'),
            body=request.POST.get('body'),
            pinned=request.POST.get('pinned') == 'on',
            visibility='public',
            published_at=timezone.now(),
            season=season,
            created_by=request.user,
        )
    return redirect('home')


@login_required
def edit_announcement(request, announcement_id):
    if not is_officer(request.user):
        return redirect('home')
    ann = get_object_or_404(Announcement, id=announcement_id)
    if request.method == 'POST':
        ann.title = request.POST.get('title')
        ann.body  = request.POST.get('body')
        ann.save()
    return redirect('home')


@login_required
def delete_announcement(request, announcement_id):
    if not is_officer(request.user):
        return redirect('home')
    if request.method == 'POST':
        get_object_or_404(Announcement, id=announcement_id).delete()
    return redirect('home')


@login_required
def pin_announcement(request, announcement_id):
    if not is_officer(request.user):
        return redirect('home')
    if request.method == 'POST':
        ann = get_object_or_404(Announcement, id=announcement_id)
        ann.pinned = not ann.pinned
        ann.save()
    return redirect('home')


# ── Events (members + officers only) ─────────────────────────────────────────

@login_required
def events(request):
    if is_user_admin(request.user):
        return redirect('manage_roles')

    all_events = Event.objects.all().order_by('start_time')
    locations  = Location.objects.all()
    event_data = []
    for event in all_events:
        rsvp_count    = EventRSVP.objects.filter(event=event).count()
        rsvps         = EventRSVP.objects.filter(event=event).select_related('user__profile')
        is_registered = EventRSVP.objects.filter(event=event, user=request.user).exists()
        fill_pct      = (rsvp_count / event.capacity * 100) if event.capacity else 0
        event_data.append({
            'event':           event,
            'rsvp_count':      rsvp_count,
            'rsvps':           rsvps,
            'is_registered':   is_registered,
            'fill_percentage': fill_pct,
        })
    return render(request, 'pickleApp/events.html', {
        'event_data': event_data,
        'locations':  locations,
    })


@login_required
def event_signup(request, event_id):
    if is_user_admin(request.user):
        return redirect('manage_roles')
    if request.method == 'POST':
        event = get_object_or_404(Event, id=event_id)
        already_registered = EventRSVP.objects.filter(event=event, user=request.user).exists()
        rsvp_count = EventRSVP.objects.filter(event=event).count()

        if already_registered or not event.capacity or rsvp_count < event.capacity:
            EventRSVP.objects.get_or_create(event=event, user=request.user, defaults={'status': 'registered'})
    return redirect('events')

def announcements_view(request):
    announcements = Announcement.objects.all()
    return render(request, 'pickleApp/announcements.html', {
        'announcements': announcements
    })


# ── Messaging (members + officers only) ──────────────────────────────────────

@login_required
def messaging_home(request):
    if is_user_admin(request.user):
        return redirect('manage_roles')
    threads         = request.user.threads.all().order_by('-updated_at')
    selected_thread = threads.first() if threads.exists() else None
    messages        = selected_thread.messages.all() if selected_thread else []
    return render(request, 'pickleApp/messages.html', {
        'threads':         threads,
        'selected_thread': selected_thread,
        'messages':        messages,
    })


@login_required
def thread_view(request, thread_id):
    if is_user_admin(request.user):
        return redirect('manage_roles')
    thread  = get_object_or_404(MessageThread, id=thread_id, participants=request.user)
    threads = request.user.threads.all().order_by('-updated_at')
    return render(request, 'pickleApp/messages.html', {
        'threads':         threads,
        'selected_thread': thread,
        'messages':        thread.messages.all(),
    })


@login_required
def fetch_new_messages(request, thread_id):
    thread = get_object_or_404(MessageThread, id=thread_id, participants=request.user)
    last_timestamp = request.GET.get('since')
    if last_timestamp:
        from django.utils.dateparse import parse_datetime
        new_messages = thread.messages.filter(timestamp__gt=parse_datetime(last_timestamp))
    else:
        new_messages = thread.messages.none()

    data = []
    for msg in new_messages:
        p = msg.sender.profile
        data.append({
            'sender_id': str(msg.sender.id),
            'sender':    f"{p.first_name} {p.last_name}",
            'initials':  f"{p.first_name[:1].upper()}{p.last_name[:1].upper()}",
            'is_me':     msg.sender == request.user,
            'content':   msg.content,
            'timestamp': msg.timestamp.isoformat(),
        })
    return JsonResponse({'messages': data})


@login_required
def send_message(request, thread_id):
    if request.method == 'POST':
        thread  = get_object_or_404(MessageThread, id=thread_id, participants=request.user)
        content = request.POST.get('content', '').strip()
        if content:
            msg = Message.objects.create(thread=thread, sender=request.user, content=content)
            thread.save()
            p = request.user.profile
            return JsonResponse({
                'ok':        True,
                'sender_id': str(request.user.id),
                'initials':  f"{p.first_name[:1].upper()}{p.last_name[:1].upper()}",
                'is_me':     True,
                'content':   content,
                'timestamp': msg.timestamp.isoformat(),
            })
    return JsonResponse({'ok': False}, status=400)


@login_required
def search_users(request):
    query   = request.GET.get('q', '')
    results = []
    if query:
        profiles = Profile.objects.filter(
            Q(first_name__icontains=query) | Q(last_name__icontains=query)
        ).exclude(user=request.user)
        results = [{'id': str(p.user.id), 'name': f'{p.first_name} {p.last_name}'} for p in profiles]
    return JsonResponse({'users': results})


@login_required
def create_thread(request):
    if is_user_admin(request.user):
        return redirect('manage_roles')
    if request.method == 'POST':
        other_user = get_object_or_404(User, id=request.POST.get('user_id'))
        existing   = MessageThread.objects.filter(
            participants=request.user
        ).filter(
            participants=other_user
        ).annotate(count=models.Count('participants')).filter(count=2).first()
        if existing:
            return redirect('thread_view', thread_id=existing.id)
        thread = MessageThread.objects.create()
        thread.participants.add(request.user, other_user)
        return redirect('thread_view', thread_id=thread.id)


# ── Join Club ─────────────────────────────────────────────────────────────────

def join_club(request):
    submitted_email = ''
    error_message = ''
    confirmation_message = ''

    if request.method == 'POST':
        submitted_email = request.POST.get('email', '').strip()
        if not submitted_email:
            error_message = 'Please enter an email address.'
        else:
            try:
                validate_email(submitted_email)
                _, created = JoinClubEmail.objects.get_or_create(email=submitted_email)
                if created:
                    confirmation_message = f'Thanks! We received {submitted_email}.'
                else:
                    confirmation_message = f'{submitted_email} is already on the club join list.'
            except ValidationError:
                error_message = 'Please enter a valid email address.'

    return render(request, 'pickleApp/join_club.html', {
        'submitted_email': submitted_email,
        'error_message': error_message,
        'confirmation_message': confirmation_message,
    })


@login_required
def remove_join_club_email(request, email_id):
    if not is_officer(request.user):
        return redirect('home')

    if request.method == 'POST':
        get_object_or_404(JoinClubEmail, id=email_id).delete()

    return redirect('home')


@login_required
def merch(request):
    if is_user_admin(request.user):
        return redirect('manage_roles')

    products = [
        {
            'name': 'Hoodie Pickleball',
            'caption': 'Designed for comfort on and off the court, our club hoodie features a soft cotton blend with a modern fit.',
            'price': '45.00',
            'badge': 'New Arrival',
            'art_class': 'art-tee',
            'image': 'pickleApp/images/UVAHoodie.jpeg',
        },
        {
            'name': 'HEAD Radical PRO15 Pickleball Paddle',
            'caption': 'mico-forged raw carbon performance for a perfectly balanced, responsive playing experience',
            'price': '199.95',
            'badge': 'Limited Edition',
            'art_class': 'art-tee',
            'image': 'pickleApp/images/HeadRadicalProX.jpg',
        },
        {
            'name': 'HEAD Radical TOUR EX15 Pickleball Paddle',
            'caption': 'Consistent feel with explosive yet controlled performance, featuring an extended shape for extra reach',
            'price': '169.95',
            'badge': 'New Arrival',
            'art_class': 'art-tee',
            'image': 'pickleApp/images/RadicalTour.jpg',
        },
        {
            'name': 'LifeTime LT Pro 48-3 pack',
            'caption': 'Designed for players who want a fast, true, and durable pickleball,',
            'price': '12.99',
            'badge': '',
            'art_class': 'art-tee',
            'image': 'pickleApp/images/LifetimePb.jpg',
        },

    ]

    return render(request, 'pickleApp/merch.html', {
        'products': products,
    })
