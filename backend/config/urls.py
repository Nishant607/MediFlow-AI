from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse, HttpResponse
from apps.audit.views import HealthCheckView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def root_welcome_view(request):
    if request.method == 'HEAD':
        return HttpResponse(status=200)
    return JsonResponse({
        "project": "MediFlow-AI Cloud-Native Hospital System API",
        "status": "online",
        "health_check": "/api/health/",
        "interactive_documentation": "/api/docs/",
        "schema": "/api/schema/",
    })


def system_migrate_view(request):
    try:
        from django.core.management import call_command
        call_command('migrate', interactive=False)
        return JsonResponse({"status": "ok", "message": "All pending database migrations executed successfully."})
    except Exception as e:
        return JsonResponse({"status": "error", "detail": str(e)}, status=500)


urlpatterns = [
    path('', root_welcome_view, name='root-welcome'),
    path('admin/', admin.site.urls),
    path('api/health/', HealthCheckView.as_view(), name='health-check'),
    path('api/system/migrate/', system_migrate_view, name='system-migrate'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/auth/', include('apps.users.urls')),
    path('api/patients/', include('apps.patients.urls')),
    path('api/doctors/', include('apps.doctors.urls')),
    path('api/appointments/', include('apps.appointments.urls')),
    path('api/departments/', include('apps.departments.urls')),
    path('api/medical-records/', include('apps.medical_records.urls')),
    path('api/billing/', include('apps.billing.urls')),
    path('api/notifications/', include('apps.notifications.urls')),
    path('api/ai-assistant/', include('apps.ai_assistant.urls')),
    path('api/audit/', include('apps.audit.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
