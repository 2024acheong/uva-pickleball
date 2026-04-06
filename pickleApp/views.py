import os
 
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from google.oauth2 import id_token
from google.auth.transport import requests 
from django.contrib.auth import login, logout
from django.utils import timezone
from django.db import models
from .models import MessageThread, Message, User, Profile, Announcement, Event, EventRSVP, UserRole, Role, Location, Season
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from datetime import date
from PIL import Image
from io import BytesIO
from django.core.files.base import ContentFile

 # ── Auth ────────────────────────────────────────────────────────────────────
@csrf_exempt

def sign_in(request):
    # return render(request, 'pickleApp/sign_in.html')
    return render(request, 'pickleApp/sign_in.html', {
        'login_uri': request.build_absolute_uri('/auth-receiver/')
    })
 
@csrf_exempt
def auth_receiver(request):
    """
    Google calls this URL after the user has signed in with their Google account.
    """
    print('Inside')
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
        profile.last_name = user_data.get('family_name', '')
        profile.save()

    user.backend = 'django.contrib.auth.backends.ModelBackend'
    login(request, user)
    request.session['user_data'] = user_data

    # You could also authenticate the user here using the details from Google (https://docs.djangoproject.com/en/4.2/topics/auth/default/#how-to-log-a-user-in)
    return redirect('home')
 
def sign_out(request):
    request.session.pop('user_data', None)
    logout(request)
    return redirect('sign_in')

# def profile(request):
#     return render(request, 'pickleApp/profile.html')

# def home(request):
#     #if 'user_data' not in request.session:
#         #return redirect('sign_in')
#     user_data = request.session.get('user_data')
#     if (request.user.is_staff if request.user.is_authenticated else False):
#         return render(request, "pickleApp/execHome.html")
    
#     return render(request, "pickleApp/home.html")
# ── Main pages ───────────────────────────────────────────────────────────────
def home(request):
    announcements = Announcement.objects.order_by('-pinned', '-published_at')[:10]
    events_registered = EventRSVP.objects.filter(user=request.user).count() if request.user.is_authenticated else 0
    context = {
        'announcements': announcements,
        'events_registered': events_registered,
    }
    if request.user.is_staff:
        return render(request, 'pickleApp/execHome.html', context)
    return render(request, 'pickleApp/home.html', context)


@login_required
def profile(request):
    prof = get_object_or_404(Profile, user=request.user)
    if request.method == 'POST' and request.FILES.get('profile_picture'):
        print("--- DEBUG: Upload started ---")  # Log 1
        try:
            uploaded_img = request.FILES['profile_picture']
            img = Image.open(uploaded_img)
            print("--- DEBUG: Image opened with Pillow ---")  # Log 2

            # Resize logic...
            width, height = img.size
            min_side = min(width, height)
            left = (width - min_side) / 2
            top = (height - min_side) / 2
            right = (width + min_side) / 2
            bottom = (height + min_side) / 2

            img = img.crop((left, top, right, bottom))
            img = img.resize((300, 300), Image.Resampling.LANCZOS)
            print("--- DEBUG: Resize complete ---")

            # --- ADD THESE LINES TO FIX THE RGBA ERROR ---
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
                print("--- DEBUG: Converted RGBA to RGB ---")
            # ----------------------------------------------

            temp_thumb = BytesIO()
            img.save(temp_thumb, format="JPEG", quality=90)

            temp_thumb = BytesIO()
            img.save(temp_thumb, format="JPEG", quality=90)
            temp_thumb.seek(0)
            print("--- DEBUG: Image converted to BytesIO ---")  # Log 4

            if prof.profile_picture:
                prof.profile_picture.delete(save=False)

            prof.profile_picture.save(
                f"user_{request.user.id}.jpg",
                ContentFile(temp_thumb.read()),
                save=True
            )
            print("--- DEBUG: Save successful ---")  # Log 5
            return redirect('profile')

        except Exception as e:
            print(f"--- DEBUG ERROR: {e} ---")  # THIS WILL CATCH THE EXACT ERROR
            raise e

    # if request.method == 'POST' and request.FILES.get('profile_picture'):
    #     uploaded_img = request.FILES['profile_picture']
    #     img = Image.open(uploaded_img)
    #
    #     width, height = img.size
    #     min_side = min(width, height)
    #
    #     left = (width - min_side) / 2
    #     top = (height - min_side) / 2
    #     right = (width + min_side) / 2
    #     bottom = (height + min_side) / 2
    #
    #     img = img.crop((left, top, right, bottom))
    #     img = img.resize((300, 300), Image.LANCZOS)
    #
    #     temp_thumb = BytesIO()
    #     img.save(temp_thumb, format="JPEG", quality=90)
    #     temp_thumb.seek(0)
    #
    #     if prof.profile_picture:
    #         prof.profile_picture.delete(save=False)
    #
    #     prof.profile_picture.save(
    #         f"user_{request.user.id}.jpg",
    #         ContentFile(temp_thumb.read()),
    #         save=True
    #     )
    #     return redirect('profile')

    if prof.profile_picture:
        picture_url = prof.profile_picture.url
    else:
        picture_url = request.session.get('user_data', {}).get('picture', 'https://via.placeholder.com/80')

    context = {
        'profile': prof,
        'email': request.user.email,
        'role': 'Officer' if request.user.is_staff else 'Member',
        'events_registered': EventRSVP.objects.filter(user=request.user).count(),
        'events_attended': EventRSVP.objects.filter(user=request.user, status='attended').count(),
        'picture': picture_url,
        'email_verified': request.session.get('user_data', {}).get('email_verified', False),
    }
    return render(request, 'pickleApp/profile.html', context)

# ── Messaging ────────────────────────────────────────────────────────────────
@login_required
def messaging_home(request):
    threads = request.user.threads.all().order_by('-updated_at')
    selected_thread = threads.first() if threads.exists() else None
    messages = selected_thread.messages.all() if selected_thread else []
    return render(request, 'pickleApp/messages.html', {
        'threads':         threads,
        'selected_thread': selected_thread,
        'messages':        messages,
    })


@login_required
def thread_view(request, thread_id):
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
        last_dt      = parse_datetime(last_timestamp)
        new_messages = thread.messages.filter(timestamp__gt=last_dt)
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
    """Accepts POST, saves message, returns JSON so the page never reloads."""
    if request.method == 'POST':
        thread  = get_object_or_404(MessageThread, id=thread_id, participants=request.user)
        content = request.POST.get('content', '').strip()
        if content:
            msg = Message.objects.create(thread=thread, sender=request.user, content=content)
            thread.save()  # bumps updated_at so sidebar order stays correct
            p = request.user.profile
            return JsonResponse({
                'ok':       True,
                'sender_id': str(request.user.id),
                'initials': f"{p.first_name[:1].upper()}{p.last_name[:1].upper()}",
                'is_me':    True,
                'content':  content,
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
        results = [
            {'id': str(p.user.id), 'name': f'{p.first_name} {p.last_name}'}
            for p in profiles
        ]
    return JsonResponse({'users': results})


@login_required
def create_thread(request):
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
"""
def dev_login(request):
    from pickleApp.models import User
    from django.contrib.auth import login
    user = User.objects.get(email='test@test.com')
    user.backend = 'django.contrib.auth.backends.ModelBackend'
    login(request, user)
    return redirect('home')"""

# ── Events ────────────────────────────────────────────────────────────────
@login_required
def events(request):
    events = Event.objects.all().order_by('start_time')
    locations = Location.objects.all()
    event_data = []
    user = request.user if request.user.is_authenticated else None
    for event in events:
        rsvp_count = EventRSVP.objects.filter(event=event).count()
        rsvps = EventRSVP.objects.filter(event=event).select_related('user__profile')
        is_registered = False
        if user is not None:
            is_registered = EventRSVP.objects.filter(event=event, user=user).exists()
        fill_percentage = (rsvp_count / event.capacity * 100) if event.capacity else 0
        event_data.append({
            'event': event,
            'rsvp_count': rsvp_count,
            'rsvps': rsvps,
            'is_registered': is_registered,
            'fill_percentage': fill_percentage
        })
    return render(request, 'pickleApp/events.html', {'event_data': event_data, 'locations': locations})

@login_required
def event_signup(request, event_id):
    if not request.user.is_authenticated:
        return redirect('sign_in')

    if request.method == 'POST':
        event = get_object_or_404(Event, id=event_id)
        #double RSVP
        EventRSVP.objects.get_or_create(event=event, user=request.user, defaults={'status': 'registered'})
    return redirect('events')

def execHome(request):
    announcements = Announcement.objects.order_by('-published_at')[:5]
    context = {
        'announcements':     announcements,
    }
    return render(request, 'pickleApp/execHome.html', context)

@login_required
def manage_roles(request):
    if not request.user.is_staff:
        return redirect('home')
    
    users = User.objects.all().prefetch_related('userrole_set__role')
    roles = Role.objects.all()
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        role_id = request.POST.get('role_id')
        action = request.POST.get('action')  # 'add' or 'remove'
        
        target_user = get_object_or_404(User, id=user_id)
        role = get_object_or_404(Role, id=role_id)
        
        if action == 'add':
            UserRole.objects.get_or_create(user=target_user, role=role)
            if role.name.lower() in ['officer', 'admin', 'administrator']:
                target_user.is_staff = True
                target_user.save()
        elif action == 'remove':
            UserRole.objects.filter(user=target_user, role=role).delete()
            if role.name.lower() in ['officer', 'admin', 'administrator']:
                target_user.is_staff = False
                target_user.save()
        
        return redirect('manage_roles')
    
    return render(request, 'pickleApp/adminDash.html', {
        'users': users,
        'roles': roles,
    })

@login_required
def create_event(request):
    if not request.user.is_staff:
        return redirect('events')
    if request.method == 'POST':
        from django.utils.dateparse import parse_datetime
        from datetime import date
        
        location_id = request.POST.get('location_id')
        location = Location.objects.get(id=location_id) if location_id else None
        
        season = Season.objects.filter(is_active=True).first()
        if not season:
            season = Season.objects.create(
                name='Default Season',
                start_date=date.today(),
                end_date=date(date.today().year, 12, 31),
                is_active=True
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
    if not request.user.is_staff:
        return redirect('events')
    event = get_object_or_404(Event, id=event_id)
    if request.method == 'POST':
        from django.utils.dateparse import parse_datetime
        location_id = request.POST.get('location_id')
        event.title = request.POST.get('title')
        event.description = request.POST.get('description', '')
        event.event_type = request.POST.get('event_type')
        event.start_time = parse_datetime(request.POST.get('start_time'))
        event.end_time = parse_datetime(request.POST.get('end_time'))
        event.capacity = request.POST.get('capacity') or None
        event.location = Location.objects.get(id=location_id) if location_id else None
        event.save()
    return redirect('events')

@login_required
def delete_event(request, event_id):
    if not request.user.is_staff:
        return redirect('events')
    if request.method == 'POST':
        get_object_or_404(Event, id=event_id).delete()
    return redirect('events')

@login_required
def create_announcement(request):
    if not request.user.is_staff:
        return redirect('home')
    if request.method == 'POST':
        from django.utils import timezone
        season = Season.objects.filter(is_active=True).first()
        if not season:
            from datetime import date
            season = Season.objects.create(
                name='Default Season',
                start_date=date.today(),
                end_date=date(date.today().year, 12, 31),
                is_active=True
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
    if not request.user.is_staff:
        return redirect('home')
    ann = get_object_or_404(Announcement, id=announcement_id)
    if request.method == 'POST':
        ann.title = request.POST.get('title')
        ann.body = request.POST.get('body')
        ann.save()
    return redirect('home')

@login_required
def delete_announcement(request, announcement_id):
    if not request.user.is_staff:
        return redirect('home')
    if request.method == 'POST':
        get_object_or_404(Announcement, id=announcement_id).delete()
    return redirect('home')

@login_required
def pin_announcement(request, announcement_id):
    if not request.user.is_staff:
        return redirect('home')
    if request.method == 'POST':
        ann = get_object_or_404(Announcement, id=announcement_id)
        ann.pinned = not ann.pinned
        ann.save()
    return redirect('home')
