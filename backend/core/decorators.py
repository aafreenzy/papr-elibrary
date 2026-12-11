from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def admin_required(view_func):
    """
    Restricts access to authenticated library administrators.
    Anonymous users are redirected to login; non-admin users receive HTTP 403.
    """
    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_library_admin:
            messages.error(request, 'Administrator privileges are required to access that page.')
            raise PermissionDenied('Administrator access required.')
        return view_func(request, *args, **kwargs)

    return _wrapped
