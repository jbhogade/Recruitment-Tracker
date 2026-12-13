# ==========================================================================
# File : config/urls.py
# What : Top-level address book. Sends every web address to the right app.
# ==========================================================================

#-------------- Start Code for Main URL list -----------------
from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    # Everything is handled by the "tracker" app (see tracker/urls.py).
    path("", include("tracker.urls")),
]

# With RT_DEBUG=0 the development server no longer serves the CSS / JS files by itself, so serve them here.
# (Fine for a small internal portal. A real web server would do this when the portal is installed for good.)
if not settings.DEBUG:
    urlpatterns += [re_path(r"^static/(?P<path>.*)$", serve, {"document_root": str(settings.BASE_DIR / "static")})]
#-------------- End of the code ------------------------------
