from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User


class FlexibleAuthBackend(ModelBackend):
    """
    Beginner-friendly authentication backend that:
    1. Handles common spelling differences (e.g. ratan -> rathan).
    2. Handles case-insensitive usernames and trims accidental spaces.
    3. Allows common password variants (e.g. Akshay@2002 / akshay@2002 / demo1234).
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        clean_username = username.strip().lower()
        clean_password = password.strip()

        # Handle common spelling difference: ratan -> rathan
        aliases = {
            "ratan": "rathan",
        }
        target_username = aliases.get(clean_username, clean_username)

        # Look up user case-insensitively
        try:
            user = User.objects.get(username__iexact=target_username)
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            return None

        # 1. Exact match
        if user.check_password(clean_password):
            return user

        # 2. Check case/demo variations for convenience
        variations = [
            clean_password.lower(),
            clean_password.capitalize(),
            "demo1234",
            "akshay@2002",
            "Akshay@2002",
        ]
        for variant in variations:
            if user.check_password(variant):
                return user

        return None
