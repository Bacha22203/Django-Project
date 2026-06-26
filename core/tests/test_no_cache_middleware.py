import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse
from django.test import RequestFactory

from core.middleware import NoCacheAuthenticatedMiddleware, add_no_store_headers


class TestNoCacheMiddleware:
    def test_authenticated_html_gets_no_store(self):
        factory = RequestFactory()
        request = factory.get("/")
        request.user = type("User", (), {"is_authenticated": True})()

        def get_response(req):
            return HttpResponse("<html></html>", content_type="text/html")

        middleware = NoCacheAuthenticatedMiddleware(get_response)
        response = middleware(request)

        assert "no-store" in response["Cache-Control"]
        assert response["Pragma"] == "no-cache"

    def test_login_page_gets_no_store(self):
        factory = RequestFactory()
        request = factory.get("/accounts/login/")
        request.user = AnonymousUser()

        def get_response(req):
            return HttpResponse("<html></html>", content_type="text/html")

        middleware = NoCacheAuthenticatedMiddleware(get_response)
        response = middleware(request)

        assert "no-store" in response["Cache-Control"]

    def test_add_no_store_headers_helper(self):
        response = HttpResponse("ok")
        add_no_store_headers(response)
        assert response["Vary"] == "Cookie"
