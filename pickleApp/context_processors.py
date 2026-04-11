from .models import Profile


def user_profile_picture(request):
    picture_url = 'https://via.placeholder.com/80'

    if request.user.is_authenticated:
        try:
            prof = Profile.objects.get(user=request.user)
            if prof.profile_picture:
                picture_url = prof.profile_picture.url
            else:
                # Fallback to Google session data
                picture_url = request.session.get('user_data', {}).get('picture', picture_url)
        except Profile.DoesNotExist:
            pass

    return {'picture': picture_url}
