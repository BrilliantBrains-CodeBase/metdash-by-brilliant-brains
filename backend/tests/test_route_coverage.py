"""Deny-by-default guard: every /api route must sit behind authentication.

We flatten each route's dependency tree and require that ``current_principal``
(which every guard — require(), brand_scope — ultimately depends on) is present.
A newly added endpoint that forgets its guard will fail here."""

from app.auth.dependencies import current_principal
from app.main import app

# Deliberately public endpoints.
PUBLIC = {
    "/api/auth/login",
    "/api/auth/accept-invite",
}


def _all_calls(dependant):
    calls = []
    if dependant.call is not None:
        calls.append(dependant.call)
    for sub in dependant.dependencies:
        calls.extend(_all_calls(sub))
    return calls


def test_every_api_route_requires_auth():
    unguarded = []
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api"):
            continue
        if path in PUBLIC:
            continue
        dependant = getattr(route, "dependant", None)
        if dependant is None:
            unguarded.append(path)
            continue
        if current_principal not in _all_calls(dependant):
            unguarded.append(path)
    assert not unguarded, f"Unguarded /api routes: {sorted(set(unguarded))}"
