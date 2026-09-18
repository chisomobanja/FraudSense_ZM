from slowapi import Limiter
from slowapi.util import get_remote_address

# Shared limiter instance. Previously built inline inside create_app() in
# bootstrap.py, which meant no route module could import the same instance
# to decorate a route with @limiter.limit(...). Hoisted here so both
# bootstrap.py (which registers it on app.state) and route modules (which
# decorate individual endpoints) share one Limiter.
limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])
