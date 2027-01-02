from django.shortcuts import get_object_or_404
from rest_framework import generics, status, views
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser

from django.db.models import Q
from apps.users.permissions import IsPatient, IsAdmin, IsApprovedDoctor
from apps.audit.models import AuditLog
from apps.audit.signals import get_client_ip

from apps.ai_assistant.models import KnowledgeDocument, DocumentChunk, Message
from apps.ai_assistant.serializers import (
    MessageSerializer,
    KnowledgeDocumentSerializer,
    ChatRequestSerializer
)
from apps.ai_assistant.throttles import AIChatThrottle
from apps.ai_assistant.services.assistant import BUSY_MESSAGE, HISTORY_MESSAGES, answer
from apps.ai_assistant.services.guardrails import is_emergency_message, EMERGENCY_RESPONSE
from apps.ai_assistant.services.retrieval import get_relevant_chunks
from apps.ai_assistant.services.llm_client import get_llm_response, is_failure_message
from apps.ai_assistant.services.text_extraction import extract_text
from apps.ai_assistant.services.chunking import split_into_chunks
from apps.ai_assistant.services.report_summarizer import summarize_report
from apps.ai_assistant.services.patient_summarizer import summarize_patient_history
from apps.medical_records.models import MedicalReport
from apps.medical_records.permissions import user_can_access_patient_records
from apps.patients.models import PatientProfile
from apps.departments.models import EmergencyContact


class ChatView(views.APIView):
    permission_classes = [IsPatient | IsApprovedDoctor]
    throttle_classes = [AIChatThrottle]

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_message = serializer.validated_data['message']

        patient_profile = getattr(request.user, 'patient_profile', None)

        # Save user message
        Message.objects.create(
            user=request.user,
            patient=patient_profile,
            role='user',
            content=user_message
        )

        # Emergency check
        if is_emergency_message(user_message):
            reply = EMERGENCY_RESPONSE
            grounded = False
        else:
            chunks = get_relevant_chunks(user_message)
            if not chunks:
                if getattr(request.user, 'role', '') == 'doctor':
                    reply = (
                        "No specific hospital protocol or guideline found for this query in the knowledge base. "
                        "Please refer to standard clinical protocols."
                    )
                else:
                    reply = (
                        "I don't have specific information about that in our hospital records. "
                        "Please contact the hospital directly for assistance."
                    )
                grounded = False
            else:
                reply = get_llm_response(chunks, user_message)
                grounded = not is_failure_message(reply)

        # Save assistant message
        Message.objects.create(
            user=request.user,
            patient=patient_profile,
            role='assistant',
            content=reply
        )

        return Response(
            {
                "reply": reply,
                "grounded": grounded
            },
            status=status.HTTP_200_OK
        )


class AssistantView(views.APIView):
    """
    The chatbot for patients, approved doctors and admins. It looks up data the user may see and
    returns `actions`: cards the user must confirm. Nothing is changed by this endpoint itself.
    """
    permission_classes = [IsPatient | IsApprovedDoctor | IsAdmin]
    throttle_classes = [AIChatThrottle]

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        text = serializer.validated_data['message']
        user = request.user

        # Doctors and admins use these words about other people, so only patients get the alert.
        if user.role == 'patient' and is_emergency_message(text):
            reply, actions, emergency = self._emergency_reply(), [], True
        else:
            recent = list(Message.objects.filter(user=user).order_by('-created_at', '-id')[:HISTORY_MESSAGES])
            history = [{'role': m.role, 'content': m.content} for m in reversed(recent)]
            reply, actions = answer(user, [*history, {'role': 'user', 'content': text}])
            emergency = False

        # A failed answer is shown once but not kept, so it cannot confuse later answers.
        if reply != BUSY_MESSAGE and not is_failure_message(reply):
            patient = getattr(user, 'patient_profile', None)
            Message.objects.create(user=user, patient=patient, role='user', content=text)
            Message.objects.create(user=user, patient=patient, role='assistant', content=reply)

        return Response({'reply': reply, 'actions': actions, 'emergency': emergency}, status=status.HTTP_200_OK)

    @staticmethod
    def _emergency_reply():
        contacts = EmergencyContact.objects.filter(is_active=True).exclude(phone_number='112')[:4]
        lines = [f'- {contact.name}: {contact.phone_number}' for contact in contacts]
        return '\n'.join([
            EMERGENCY_RESPONSE, '',
            'Yeh emergency ho sakti hai. Turant 112 par call karein ya nazdeeki emergency mein jayein.', '',
            'Emergency numbers:', '- National emergency number (India): 112', *lines,
        ])


class MessageHistoryView(generics.ListAPIView):
    permission_classes = [IsPatient | IsApprovedDoctor | IsAdmin]
    serializer_class = MessageSerializer

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, 'patient_profile') and user.patient_profile:
            return Message.objects.filter(Q(user=user) | Q(patient=user.patient_profile)).order_by('created_at', 'id')
        return Message.objects.filter(user=user).order_by('created_at', 'id')

    def delete(self, request):
        """Clears the user's own chat."""
        self.get_queryset().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DocumentListCreateView(views.APIView):
    permission_classes = [IsAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        documents = KnowledgeDocument.objects.all().order_by('-created_at')
        serializer = KnowledgeDocumentSerializer(documents, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = KnowledgeDocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        doc = serializer.save(uploaded_by=request.user)

        # Extract text & chunk
        extracted_text = extract_text(doc.file)
        chunk_texts = split_into_chunks(extracted_text)

        if chunk_texts:
            chunks_to_create = [
                DocumentChunk(
                    document=doc,
                    chunk_text=ct,
                    chunk_index=i
                )
                for i, ct in enumerate(chunk_texts)
            ]
            DocumentChunk.objects.bulk_create(chunks_to_create)

        # Audit log
        AuditLog.objects.create(
            user=request.user,
            action='KB_DOCUMENT_UPLOADED',
            ip_address=get_client_ip(request)
        )

        doc_data = KnowledgeDocumentSerializer(doc).data

        if not extracted_text or not chunk_texts:
            return Response(
                {
                    "message": "Document uploaded, but no readable text could be extracted from it.",
                    "document": doc_data
                },
                status=status.HTTP_201_CREATED
            )

        return Response(
            {
                "message": "Document uploaded and processed successfully.",
                "document": doc_data
            },
            status=status.HTTP_201_CREATED
        )


DocumentListView = DocumentListCreateView
DocumentUploadView = DocumentListCreateView


class ToggleDocumentActiveView(views.APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        doc = get_object_or_404(KnowledgeDocument, pk=pk)
        doc.is_active = not doc.is_active
        doc.save()
        return Response(
            {
                "message": "Document status updated.",
                "is_active": doc.is_active
            },
            status=status.HTTP_200_OK
        )


class DocumentDeleteView(views.APIView):
    permission_classes = [IsAdmin]

    def delete(self, request, pk):
        doc = get_object_or_404(KnowledgeDocument, pk=pk)
        title = doc.title

        # Create audit log before instance deletion
        AuditLog.objects.create(
            user=request.user,
            action='KB_DOCUMENT_DELETED',
            ip_address=get_client_ip(request)
        )

        doc.delete()
        return Response(
            {"message": f"Document '{title}' deleted successfully."},
            status=status.HTTP_200_OK
        )


class ReportSummaryView(views.APIView):
    permission_classes = [IsPatient | IsApprovedDoctor]
    throttle_classes = [AIChatThrottle]

    def post(self, request, report_id):
        if getattr(request.user, 'role', '') == 'patient':
            patient_profile = getattr(request.user, 'patient_profile', None)
            report = get_object_or_404(MedicalReport, id=report_id, patient=patient_profile)
        else:
            report = get_object_or_404(MedicalReport, id=report_id)
            if not user_can_access_patient_records(request.user, report.patient):
                return Response(
                    {"detail": "You do not have permission to access this report."},
                    status=status.HTTP_403_FORBIDDEN
                )

        summary = summarize_report(report)
        return Response(
            {
                "summary": summary,
                "report_id": report.id
            },
            status=status.HTTP_200_OK
        )


class PatientHistorySummaryView(views.APIView):
    permission_classes = [IsApprovedDoctor]
    throttle_classes = [AIChatThrottle]

    def post(self, request, patient_id):
        patient = get_object_or_404(PatientProfile, id=patient_id)
        if not user_can_access_patient_records(request.user, patient):
            return Response(
                {"detail": "You do not have permission to access this patient's records."},
                status=status.HTTP_403_FORBIDDEN
            )
        summary = summarize_patient_history(patient)
        return Response(
            {"summary": summary},
            status=status.HTTP_200_OK
        )
