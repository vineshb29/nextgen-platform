from app.main import app


def test_taxjarvis_routes_are_registered() -> None:
    routes = {
        (getattr(route, "path", ""), method)
        for route in app.routes
        for method in getattr(route, "methods", set())
    }

    assert ("/api/taxjarvis/config", "GET") in routes
    assert ("/api/taxjarvis/webrtc/sdp", "POST") in routes
    assert ("/api/taxjarvis/tools/run", "POST") in routes
