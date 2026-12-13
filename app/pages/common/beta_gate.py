"""
Invite login and no-indexing for the private beta (#108), enforced on the Flask server under
Dash: every request but the login page and robots.txt needs a tester's session.

NOTE: server-side on purpose. The ecodev token store is client-side (localStorage) and would
leave Dash callbacks, and the verdicts they return, open to anyone.
"""
from collections.abc import Callable
from datetime import timedelta
from html import escape
from urllib.parse import urlparse

from flask import Flask
from flask import has_request_context
from flask import redirect
from flask import request
from flask import Response
from flask import session

LOGIN_PATH = '/connexion'
LOGOUT_PATH = '/deconnexion'
_PUBLIC_PATHS = {LOGIN_PATH, '/robots.txt'}
_SESSION_KEY = 'tester'
_SESSION_DAYS = 30
_NOINDEX = 'noindex, nofollow, noarchive'
_ROBOTS = 'User-agent: *\nDisallow: /\n'
_LOGIN_PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>LuxDem bêta</title>
<style>body{{font-family:system-ui,sans-serif;max-width:22rem;margin:4rem auto;padding:0 1rem}}
input,button{{display:block;width:100%;margin:.4rem 0 1rem;padding:.5rem;font-size:1rem;
box-sizing:border-box}}.error{{color:#b00020}}</style></head>
<body><h1>LuxDem bêta</h1><p>Accès sur invitation.</p>{error}
<form method="post" action="{action}">
<label>E-mail<input name="email" type="email" autocomplete="username" required></label>
<label>Mot de passe<input name="password" type="password" autocomplete="current-password"
required></label><button type="submit">Se connecter</button></form></body></html>"""


def install_beta_gate(server: Flask,
                      secret_key: str,
                      authenticate: Callable[[str, str], bool],
                      secure_cookie: bool = False,
                      home_path: str = '/',
                      ) -> None:
    """
    Require a logged-in tester for every request to `server`, and tell crawlers to stay out.

    Purpose: wired by `dash_app.py` when config `beta.enabled` is set (the beta server).

    Args:
        server: The Flask server under Dash.
        secret_key: Signs the session cookie (config `authentication.secret_key`).
        authenticate: True for a tester's email and password (`authenticate_tester`).
        secure_cookie: Send the session cookie over HTTPS only (true behind Traefik).
        home_path: Where '/' and a login without a target lead (the beta home).
    """
    server.secret_key = secret_key
    server.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                         SESSION_COOKIE_SECURE=secure_cookie,
                         PERMANENT_SESSION_LIFETIME=timedelta(days=_SESSION_DAYS))

    @server.before_request
    def require_tester() -> Response | None:
        if session.get(_SESSION_KEY):
            return redirect(home_path) if request.path == '/' and home_path != '/' else None
        if request.path in _PUBLIC_PATHS:
            return None
        if request.method != 'GET' or request.path.startswith('/_dash'):
            return Response('Connexion requise', status=401)
        return redirect(f'{LOGIN_PATH}?next={request.full_path.rstrip("?")}')

    @server.after_request
    def forbid_indexing(response: Response) -> Response:
        response.headers['X-Robots-Tag'] = _NOINDEX
        return response

    @server.route('/robots.txt')
    def robots() -> Response:
        return Response(_ROBOTS, mimetype='text/plain')

    @server.route(LOGIN_PATH, methods=['GET', 'POST'])
    def login() -> Response | tuple[str, int]:
        action = escape(request.full_path.rstrip('?'))
        if request.method == 'GET':
            return _LOGIN_PAGE.format(error='', action=action), 200
        email = request.form.get('email', '').strip().lower()
        if not authenticate(email, request.form.get('password', '')):
            error = '<p class="error">E-mail ou mot de passe incorrect.</p>'
            return _LOGIN_PAGE.format(error=error, action=action), 401
        session.clear()
        session.permanent = True
        session[_SESSION_KEY] = email
        return redirect(_local_path(request.args.get('next', home_path), home_path))

    @server.route(LOGOUT_PATH)
    def logout() -> Response:
        session.clear()
        return redirect(LOGIN_PATH)


def current_tester() -> str | None:
    """The logged-in tester's email, for feedback rows; None outside a request or session."""
    return session.get(_SESSION_KEY) if has_request_context() else None


def _local_path(target: str, home_path: str) -> str:
    """`target` if it is a page of this site, else `home_path`: no open redirect after login."""
    parsed = urlparse(target)
    if (parsed.scheme or parsed.netloc or not target.startswith('/') or target.startswith('//')
            or parsed.path == '/'):
        return home_path
    return target
