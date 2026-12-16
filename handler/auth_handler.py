"""Auth business logic (spec 8, 11e)."""


def decode_token(token: str):
    """Verify the Supabase JWT and return the CurrentUser."""
    raise NotImplementedError  # TODO


def get_or_create_profile(user):
    """Return the profile, creating it from token claims on first sign-in."""
    raise NotImplementedError  # TODO
