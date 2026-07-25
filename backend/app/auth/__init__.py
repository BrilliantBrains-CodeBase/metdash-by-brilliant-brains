"""Authentication and role-based access control.

Single agency -> many brands. Data scope is enforced server-side at one choke
point (``dependencies.brand_scope``); roles are named bundles of permissions
defined in ``permissions.py`` (the single source of truth).
"""
