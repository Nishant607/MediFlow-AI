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


def system_test_email_view(request):
    import json, urllib.request, urllib.error
    to_email = request.GET.get('email', 'nishantchauhan1084@gmail.com')
    brevo_api_key = getattr(settings, 'BREVO_API_KEY', '')
    resend_api_key = getattr(settings, 'RESEND_API_KEY', '')

    if brevo_api_key:
        sender_email = getattr(settings, 'BREVO_SENDER_EMAIL', '') or getattr(settings, 'EMAIL_HOST_USER', '') or 'care.mediflow@gmail.com'
        sender_name = getattr(settings, 'BREVO_SENDER_NAME', 'MediFlow AI Care')
        payload = {
            "sender": {"name": sender_name, "email": sender_email},
            "to": [{"email": to_email}],
            "subject": "MediFlow AI — Brevo Live Verification Test",
            "htmlContent": "<p>This is a live test email from MediFlow AI delivered via Brevo API.</p>"
        }
        try:
            req = urllib.request.Request(
                "https://api.brevo.com/v3/smtp/email",
                data=json.dumps(payload).encode('utf-8'),
                headers={
                    "api-key": brevo_api_key,
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                }
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode('utf-8'))
                return JsonResponse({"provider": "Brevo", "status": "success", "http_code": resp.status, "body": body})
        except urllib.error.HTTPError as e:
            err_body = e.read().decode('utf-8')
            return JsonResponse({"provider": "Brevo", "error": "Brevo HTTP Error", "code": e.code, "body": err_body})
        except Exception as e:
            return JsonResponse({"provider": "Brevo", "error": str(e)})

    if resend_api_key:
        payload = {
            "from": "MediFlow Care <onboarding@resend.dev>",
            "to": [to_email],
            "subject": "MediFlow AI — Resend Live Test",
            "html": "<p>This is a test email from MediFlow AI live verification via Resend.</p>"
        }
        try:
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=json.dumps(payload).encode('utf-8'),
                headers={
                    "Authorization": f"Bearer {resend_api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                }
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = json.loads(resp.read().decode('utf-8'))
                return JsonResponse({"provider": "Resend", "status": "success", "http_code": resp.status, "body": body})
        except urllib.error.HTTPError as e:
            err_body = e.read().decode('utf-8')
            return JsonResponse({"provider": "Resend", "error": "Resend HTTP Error", "code": e.code, "body": err_body})
        except Exception as e:
            return JsonResponse({"provider": "Resend", "error": str(e)})

    return JsonResponse({"error": "Neither BREVO_API_KEY nor RESEND_API_KEY is configured in Render environment variables."})


urlpatterns = [
    path('', root_welcome_view, name='root-welcome'),
    path('admin/', admin.site.urls),
    path('api/health/', HealthCheckView.as_view(), name='health-check'),
    path('api/system/migrate/', system_migrate_view, name='system-migrate'),
    path('api/system/test-email/', system_test_email_view, name='system-test-email'),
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
