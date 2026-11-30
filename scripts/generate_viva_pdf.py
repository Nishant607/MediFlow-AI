"""
MediFlow-AI Comprehensive Viva & Project Defense Guide Generator
Generates:
1. docs/MediFlow_AI_Comprehensive_Viva_Guide.pdf (Clean multi-page PDF)
2. docs/VIVA_QUESTIONS_AND_ANSWERS.md (Markdown guide with Hinglish explanation)
"""
import os
import re

def escape_pdf_text(text):
    """Escapes parentheses and backslashes for PDF literal strings and handles unicode chars."""
    text = text.replace('•', '-').replace('–', '-').replace('—', '-').replace('“', '"').replace('”', '"').replace('’', "'")
    # clean out any emojis or non-ascii
    cleaned = []
    for ch in text:
        if ord(ch) < 128:
            cleaned.append(ch)
        else:
            cleaned.append('?')
    text = ''.join(cleaned)
    return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')

class PDFBuilder:
    def __init__(self, filename):
        self.filename = filename
        self.pages = []  # list of list of commands
        self.curr_page_commands = []
        self.width = 595
        self.height = 842
        self.margin_x = 44
        self.content_width = 507
        self.curr_y = 780
        self.page_number = 1

    def new_page(self):
        if self.curr_page_commands:
            self._add_footer_and_header()
            self.pages.append(self.curr_page_commands)
            self.curr_page_commands = []
            self.page_number += 1
        self.curr_y = 770

    def _add_footer_and_header(self):
        # Header (pages > 1)
        if self.page_number > 1:
            self.curr_page_commands.append("0.5 0.55 0.6 rg")
            self.curr_page_commands.append("BT /F1 8 Tf 44 810 Td (MEDIFLOW-AI | B.TECH CSE CAPSTONE DEFENSE & VIVA GUIDE) Tj ET")
            self.curr_page_commands.append("0.85 0.88 0.92 RG 0.5 w 44 802 m 551 802 l S")
        
        # Footer
        self.curr_page_commands.append("0.85 0.88 0.92 RG 0.5 w 44 42 m 551 42 l S")
        self.curr_page_commands.append("0.5 0.55 0.6 rg")
        self.curr_page_commands.append("BT /F1 8 Tf 44 30 Td (MediFlow-AI Hospital System & DevOps Suite) Tj ET")
        self.curr_page_commands.append(f"BT /F2 8 Tf 510 30 Td (Page {self.page_number}) Tj ET")

    def ensure_space(self, needed_pts):
        if self.curr_y - needed_pts < 58:
            self.new_page()

    def draw_cover_banner(self, title, subtitle, info_dict):
        # Top banner background
        self.curr_page_commands.append("0.0 0.45 0.52 rg")  # MediFlow Teal
        self.curr_page_commands.append("44 720 507 90 re f")
        
        self.curr_page_commands.append("1 1 1 rg")
        self.curr_page_commands.append("BT /F2 18 Tf 58 780 Td (MEDIFLOW-AI) Tj ET")
        self.curr_page_commands.append("BT /F2 12 Tf 58 760 Td (COMPREHENSIVE VIVA DEFENSE & TECHNICAL GUIDE) Tj ET")
        self.curr_page_commands.append("BT /F1 9 Tf 58 740 Td (Cloud-Native Clinical Suite & 11-Phase Enterprise DevOps Lab Evaluation) Tj ET")
        
        self.curr_y = 700
        
        # Meta box
        box_height = len(info_dict) * 14 + 14
        self.curr_page_commands.append(f"0.96 0.98 0.99 rg 44 {self.curr_y - box_height} 507 {box_height} re f")
        self.curr_page_commands.append(f"0.82 0.88 0.92 RG 1 w 44 {self.curr_y - box_height} 507 {box_height} re S")
        
        y = self.curr_y - 14
        for k, v in info_dict.items():
            self.curr_page_commands.append("0.2 0.25 0.3 rg")
            self.curr_page_commands.append(f"BT /F2 8.5 Tf 56 {y} Td ({escape_pdf_text(k)}:) Tj ET")
            self.curr_page_commands.append("0.1 0.15 0.2 rg")
            self.curr_page_commands.append(f"BT /F1 8.5 Tf 170 {y} Td ({escape_pdf_text(v)}) Tj ET")
            y -= 14
            
        self.curr_y = self.curr_y - box_height - 20

    def draw_section_heading(self, title):
        self.ensure_space(34)
        self.curr_y -= 8
        self.curr_page_commands.append("0.0 0.45 0.52 rg")
        self.curr_page_commands.append(f"44 {self.curr_y - 4} 507 20 re f")
        self.curr_page_commands.append("1 1 1 rg")
        self.curr_page_commands.append(f"BT /F2 10.5 Tf 52 {self.curr_y + 1} Td ({escape_pdf_text(title.upper())}) Tj ET")
        self.curr_y -= 26

    def draw_question(self, q_num, question_text):
        self.ensure_space(30)
        self.curr_page_commands.append("0.08 0.3 0.45 rg")  # deep blue
        q_str = f"Q{q_num}: {question_text}"
        
        # wrap if needed
        words = q_str.split(' ')
        lines = []
        curr = ""
        for w in words:
            if len(curr + " " + w) > 85:
                lines.append(curr.strip())
                curr = w
            else:
                curr += " " + w
        if curr.strip():
            lines.append(curr.strip())
            
        for line in lines:
            self.ensure_space(14)
            self.curr_page_commands.append(f"BT /F2 9.5 Tf 44 {self.curr_y} Td ({escape_pdf_text(line)}) Tj ET")
            self.curr_y -= 13
        self.curr_y -= 2

    def draw_answer_point(self, label, text, is_bullet=True):
        full_text = f"• {label}: {text}" if is_bullet else f"{label}: {text}"
        words = full_text.split(' ')
        lines = []
        curr = ""
        for w in words:
            if len(curr + " " + w) > 92:
                lines.append(curr.strip())
                curr = w
            else:
                curr += " " + w
        if curr.strip():
            lines.append(curr.strip())

        for idx, line in enumerate(lines):
            self.ensure_space(12)
            self.curr_page_commands.append("0.15 0.2 0.25 rg")
            indent = 52 if is_bullet else 44
            if idx > 0 and is_bullet:
                indent = 60
            self.curr_page_commands.append(f"BT /F1 8.5 Tf {indent} {self.curr_y} Td ({escape_pdf_text(line)}) Tj ET")
            self.curr_y -= 11.5

    def draw_hinglish_tip(self, tip_text):
        self.ensure_space(26)
        tip_str = f"[Hindi/Quick Concept]: {tip_text}"
        words = tip_str.split(' ')
        lines = []
        curr = ""
        for w in words:
            if len(curr + " " + w) > 90:
                lines.append(curr.strip())
                curr = w
            else:
                curr += " " + w
        if curr.strip():
            lines.append(curr.strip())

        box_height = len(lines) * 12 + 8
        self.ensure_space(box_height + 4)
        self.curr_page_commands.append(f"0.98 0.98 0.94 rg 44 {self.curr_y - box_height + 8} 507 {box_height} re f")
        self.curr_page_commands.append(f"0.85 0.7 0.2 RG 1 w 44 {self.curr_y - box_height + 8} 507 {box_height} re S")
        
        y = self.curr_y
        for line in lines:
            self.curr_page_commands.append("0.45 0.3 0.05 rg")
            self.curr_page_commands.append(f"BT /F1 8 Tf 52 {y} Td ({escape_pdf_text(line)}) Tj ET")
            y -= 12
        self.curr_y = y - 6

    def space(self, pts=8):
        self.curr_y -= pts

    def save(self):
        if self.curr_page_commands:
            self._add_footer_and_header()
            self.pages.append(self.curr_page_commands)
            self.curr_page_commands = []

        num_pages = len(self.pages)
        font1_id = 3 + 2 * num_pages
        font2_id = font1_id + 1
        
        page_ids = [3 + 2 * i for i in range(num_pages)]
        kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
        
        objects = []
        objects.append((1, b"<< /Type /Catalog /Pages 2 0 R >>"))
        objects.append((2, f"<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>".encode("latin1")))
        
        for i, p_cmds in enumerate(self.pages):
            stream_data = "\n".join(p_cmds).encode("latin1")
            p_obj_id = 3 + 2 * i
            c_obj_id = p_obj_id + 1
            page_dict = f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {c_obj_id} 0 R /Resources << /Font << /F1 {font1_id} 0 R /F2 {font2_id} 0 R >> >> >>".encode("latin1")
            stream_obj = f"<< /Length {len(stream_data)} >>\nstream\n".encode("latin1") + stream_data + b"\nendstream"
            objects.append((p_obj_id, page_dict))
            objects.append((c_obj_id, stream_obj))
            
        objects.append((font1_id, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"))
        objects.append((font2_id, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"))
        
        objects.sort(key=lambda x: x[0])
        
        out = [b"%PDF-1.4\n"]
        offsets = {}
        curr_offset = len(out[0])
        
        for oid, odata in objects:
            offsets[oid] = curr_offset
            chunk = f"{oid} 0 obj\n".encode("latin1") + odata + b"\nendobj\n"
            out.append(chunk)
            curr_offset += len(chunk)
            
        xref_offset = curr_offset
        total_objs = len(objects) + 1
        xref = [f"xref\n0 {total_objs}\n0000000000 65535 f \n".encode("latin1")]
        for oid in range(1, total_objs):
            off = offsets[oid]
            xref.append(f"{off:010d} 00000 n \n".encode("latin1"))
            
        out.extend(xref)
        trailer = f"trailer\n<< /Size {total_objs} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("latin1")
        out.append(trailer)
        
        with open(self.filename, "wb") as f:
            f.write(b"".join(out))
        print(f"✓ PDF Generated successfully: {self.filename} ({num_pages} pages)")


def generate_all():
    docs_dir = os.path.join(os.getcwd(), 'docs')
    os.makedirs(docs_dir, exist_ok=True)
    pdf_path = os.path.join(docs_dir, 'MediFlow_AI_Comprehensive_Viva_Guide.pdf')
    md_path = os.path.join(docs_dir, 'VIVA_QUESTIONS_AND_ANSWERS.md')

    builder = PDFBuilder(pdf_path)

    # ── COVER / HEADER BANNER ──────────────────────────────────────────
    info = {
        "Project Title": "MediFlow-AI: Cloud-Native Hospital Platform & Clinical AI",
        "Student / Developer": "Nishant (B.Tech CSE, Sem VII)",
        "Course / Subject": "ENSP461 DevOps & Automation Lab (100 Marks)",
        "Live Web Frontend": "https://medi-flow-ai-steel.vercel.app",
        "Live Backend API": "https://mediflow-backend-j3yt.onrender.com/api/",
        "Swagger API Docs": "https://mediflow-backend-j3yt.onrender.com/api/docs/",
        "GitHub Repository": "https://github.com/Nishant607/MediFlow-AI (118/118 Tests Passing)",
        "Database Architecture": "PostgreSQL (Production Cloud) + SQLite (Local Offline Dev)",
    }
    builder.draw_cover_banner("MEDIFLOW-AI", "COMPREHENSIVE VIVA GUIDE", info)

    # ── SECTION 1: ARCHITECTURE & TECH STACK ───────────────────────────
    builder.draw_section_heading("Section 1: Architecture & Tech Stack Fundamentals")

    builder.draw_question(1, "What is MediFlow-AI and what problem does it solve?")
    builder.draw_answer_point("Overview", "MediFlow-AI is a secure, cloud-native hospital management platform integrated with a Retrieval-Augmented Generation (RAG) AI clinical assistant.")
    builder.draw_answer_point("Problem Solved", "Traditional hospital portals suffer from fragmented appointment booking, lack of instant clinical context, slow communication, and disconnected DevOps pipelines. MediFlow-AI streamlines booking, automated notifications, clinical records, and hospital document queries under enterprise DevOps standards.")
    builder.draw_hinglish_tip("Sir ko bolna: Sir yeh complete Hospital Management system hai jisme AI assistant hospital policies/medical reports samajh kar answer karta hai, aur enterprise DevOps pipeline se deployed hai.")
    builder.space()

    builder.draw_question(2, "Explain the high-level 3-Tier architecture of the application.")
    builder.draw_answer_point("Tier 1 (Presentation)", "React 18 SPA bundled with Vite, styled with Tailwind CSS, deployed on Vercel Edge Network.")
    builder.draw_answer_point("Tier 2 (Application/API)", "Django 5.2 + Django REST Framework (DRF) running behind Gunicorn WSGI on Render. Handles RBAC, business logic, Celery asynchronous jobs, and RAG search.")
    builder.draw_answer_point("Tier 3 (Data Persistence)", "Managed PostgreSQL cloud database on Render for ACID relational records. Redis cache & Celery message broker for background jobs.")
    builder.draw_hinglish_tip("Sir ko bolna: 3-Tier architecture hai - Client (React on Vercel), Server (Django REST on Render), aur Data layer (PostgreSQL on Render).")
    builder.space()

    builder.draw_question(3, "Why did you choose Django + DRF over Node.js/Express or FastAPI?")
    builder.draw_answer_point("Security Batteries-Included", "Django provides out-of-the-box CSRF protection, SQL injection prevention via ORM, clickjacking defense, and robust user authorization.")
    builder.draw_answer_point("Clinical Data Modeling", "Django ORM makes complex relational mapping (Patient -> Doctor -> Department -> Appointment -> Prescription -> Invoice) fast, readable, and strictly validated via migrations.")
    builder.draw_answer_point("Python AI Ecosystem", "AI libraries (Groq SDK, TF-IDF, scikit-learn, pypdf) live natively in Python, eliminating cross-runtime inter-process IPC overhead.")
    builder.space()

    builder.draw_question(4, "Why React + Vite over traditional Create React App (CRA)?")
    builder.draw_answer_point("Build Performance", "Vite uses native browser ES Modules and Rollup/esbuild, compiling in under 4 seconds compared to CRA's 40+ seconds Webpack bundling.")
    builder.draw_answer_point("Hot Module Replacement", "Sub-second HMR allows instant clinical UI updates during development.")
    builder.space()

    # ── SECTION 2: AUTHENTICATION & SECURITY ───────────────────────────
    builder.draw_section_heading("Section 2: Authentication, JWT & Security Gates")

    builder.draw_question(5, "How does Authentication work in MediFlow-AI? What is JWT?")
    builder.draw_answer_point("JWT Architecture", "Stateless JSON Web Tokens via SimpleJWT. The client exchanges email/password for an Access Token (lifetime 60 minutes) and Refresh Token (lifetime 7 days).")
    builder.draw_answer_point("Token Payload Claims", "Custom TokenObtainPairSerializer embeds user ID, email, full_name, and role ('patient', 'doctor', 'admin') directly in the cryptographically signed JWT payload.")
    builder.draw_answer_point("Frontend Axios Interceptors", "axiosClient automatically attaches 'Authorization: Bearer <token>' to all outgoing requests. A response interceptor transparently calls /api/auth/refresh/ on 401s without disrupting the user.")
    builder.draw_hinglish_tip("Sir ko bolna: Stateless authentication hai. User login pe JWT token milta hai jo browser ke localStorage mein save hota hai aur har request ke header mein jaata hai.")
    builder.space()

    builder.draw_question(6, "How is Role-Based Access Control (RBAC) enforced?")
    builder.draw_answer_point("Backend Permissions", "Custom DRF permissions: IsPatient, IsDoctor, IsApprovedDoctor, IsAdmin. Applied at viewset and generic view levels.")
    builder.draw_answer_point("Doctor Approval Gate", "Newly registered doctors are assigned is_approved=False by default. They CANNOT view patient charts or consult until an Admin approves them via /api/doctors/{id}/approve/.")
    builder.draw_answer_point("Frontend Route Guards", "React ProtectedRoute component inspects decoded JWT claims and redirects unauthenticated or unauthorized users to /login.")
    builder.space()

    builder.draw_question(7, "How do you prevent SQL Injection, XSS, and IDOR attacks?")
    builder.draw_answer_point("SQL Injection", "100% parameterised queries through Django ORM; no raw concatenated SQL strings.")
    builder.draw_answer_point("Cross-Site Scripting (XSS)", "React auto-escapes string bindings in JSX. Django sets X-Content-Type-Options: nosniff and CSP headers.")
    builder.draw_answer_point("Insecure Direct Object Reference (IDOR)", "Endpoints explicitly scope queryset to request.user (e.g., Notification.objects.filter(user=request.user) and appointments.filter(patient=request.user.patient_profile)).")
    builder.space()

    # ── SECTION 3: DATABASE & METHODOLOGY ──────────────────────────────
    builder.draw_section_heading("Section 3: Database Architecture, SQLite vs PostgreSQL")

    builder.draw_question(8, "Why did you switch from SQLite to PostgreSQL? Where is data stored?")
    builder.draw_answer_point("Local vs Cloud", "Locally, SQLite (backend/db.sqlite3) is used for lightweight, zero-dependency development. In Production, Render Managed PostgreSQL is used.")
    builder.draw_answer_point("Why PostgreSQL in Prod?", "Render's web containers use an ephemeral filesystem — any restart or redeploy wipes local SQLite files. Cloud PostgreSQL provides permanent ACID transactions, multi-user concurrency, and automated backups.")
    builder.draw_answer_point("12-Factor App Config", "Database URI is read entirely via the DATABASE_URL environment variable via django-environ. Zero credentials exist in source code.")
    builder.draw_hinglish_tip("Sir ko bolna: Render free tier par container restart pe local file delete ho jaati hai, isliye humne production mein Cloud PostgreSQL link kiya, jo 100% permanent hai.")
    builder.space()

    builder.draw_question(9, "What happens if two patients try to book the same doctor slot at the same second?")
    builder.draw_answer_point("Race Condition Defense", "We implemented a database UniqueConstraint on Appointment: fields=['doctor', 'appointment_date', 'appointment_time'] with condition Q(status='SCHEDULED').")
    builder.draw_answer_point("Atomic Transactions", "The booking endpoint wraps creation inside with transaction.atomic(). If collision occurs, PostgreSQL raises IntegrityError, and DRF catches it returning HTTP 400 'This slot was just booked by someone else'.")
    builder.space()

    # ── SECTION 4: NOTIFICATION SYSTEM ─────────────────────────────────
    builder.draw_section_heading("Section 4: Automated Notification & Email Engine")

    builder.draw_question(10, "What technologies power the Notification System and how does it work?")
    builder.draw_answer_point("Core Engine", "Django signals (post_save on Appointment), Celery distributed task queues (@shared_task), and Django's mail subsystem.")
    builder.draw_answer_point("In-App vs Email", "Dual-delivery model: Every event writes a Notification database record for the in-portal bell icon AND dispatches an email to patient and doctor.")
    builder.draw_answer_point("Async Task Execution", "Tasks run via send_appointment_booked_notification.delay(id). In production without Redis, CELERY_TASK_ALWAYS_EAGER=True runs synchronously without blocking HTTP response.")
    builder.space()

    builder.draw_question(11, "What exact notifications and emails are sent to Patient vs Doctor?")
    builder.draw_answer_point("1. Booking Confirmation (Patient)", "Email with Doctor Name, Specialization, Department, Date, Time Slot, Rs. 500 consultation fee, patient symptoms, hospital OPD arrival instructions (arrive 15 min early), 24x7 Helpline (102), and portal link.")
    builder.draw_answer_point("1. Booking Alert (Doctor)", "Email with Patient Name, Contact Phone, Email, Gender, Appointment Date/Time slot, Department, Chief complaint, and link to view Patient Charts.")
    builder.draw_answer_point("2. Next-Day Reminder (Both)", "Automated reminder sent for tomorrow's scheduled slots: Patient gets checklist/timing; Doctor gets daily schedule agenda.")
    builder.draw_answer_point("3. Cancellation & Invoicing", "Instant slot release notice on cancellation; Invoice breakdown notice upon consultation completion.")
    builder.draw_answer_point("Rich Email Styling", "Supports both Plain-Text and Responsive HTML Email Cards with MediFlow Teal (#0098A6) branding.")
    builder.space()

    builder.draw_question(12, "How is Email delivery configured between Dev and Production?")
    builder.draw_answer_point("Development Mode", "EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'. Outgoing emails render completely in the terminal/logs with 0 cost and no SMTP server.")
    builder.draw_answer_point("Production Mode", "When EMAIL_HOST is supplied in .env, Django automatically switches to SMTP backend with TLS on port 587.")
    builder.space()

    # ── SECTION 5: AI PATIENT ASSISTANT & RAG ──────────────────────────
    builder.draw_section_heading("Section 5: AI Clinical Assistant & RAG Pipeline")

    builder.draw_question(13, "How does the AI Assistant work? What is RAG?")
    builder.draw_answer_point("RAG Architecture", "Retrieval-Augmented Generation. Instead of relying solely on LLM pretraining (which hallucinates), the system searches verified hospital manuals and feeds that exact text as context to the LLM.")
    builder.draw_answer_point("Step 1 (Ingestion)", "Admin uploads hospital policy or medical FAQ PDF/TXT. Text is extracted via pypdf and sliced into indexed DocumentChunk rows.")
    builder.draw_answer_point("Step 2 (Retrieval)", "User query is vectorized via TF-IDF (ngram_range 1 to 2). Cosine similarity compares query against all active chunks. Top-K chunks exceeding SIMILARITY_THRESHOLD (0.05) are selected.")
    builder.draw_answer_point("Step 3 (Generation)", "Retrieved chunks are formatted into a strict clinical prompt sent to Groq API running llama-3.3-70b-versatile.")
    builder.draw_answer_point("Step 4 (Safety Fallback)", "If similarity is below threshold, the LLM is bypassed and a safe fallback message is returned ('I don't have verified hospital records for this...'). Emergency triggers (e.g. severe chest pain, stroke) immediately output 102 helpline advice.")
    builder.space()

    builder.draw_question(14, "How did you solve the Windows DLL block on scipy/sklearn during local run?")
    builder.draw_answer_point("The Issue", "Windows Defender Application Control blocked scipy's compiled C/Fortran DLL (_flapack.pyd), crashing Django on startup.")
    builder.draw_answer_point("The Engineering Solution", "Created a Pure-Python TF-IDF & Cosine Similarity fallback in retrieval.py. When sklearn is available (e.g. Linux/Render/CI), it uses C-optimized vectorizer; on restricted Windows machines, it gracefully falls back to native Python Counter and math.log calculations with 0 crashes.")
    builder.space()

    # ── SECTION 6: DEVOPS, CI/CD & INFRASTRUCTURE ───────────────────────
    builder.draw_section_heading("Section 6: Enterprise DevOps, CI/CD, IaC & Observability")

    builder.draw_question(15, "Explain your CI/CD Pipeline in GitHub Actions.")
    builder.draw_answer_point("Trigger", "Auto-triggers on every git push or PR to main or develop.")
    builder.draw_answer_point("Backend Job", "Spins up Ubuntu 22.04 runner, installs Python 3.11, lints with flake8 (--select=E9,F63,F7,F82), and executes full pytest suite (118 tests).")
    builder.draw_answer_point("Frontend Job", "Node.js 20 runner, executes npm ci, verifies linting, and runs production vite build.")
    builder.draw_answer_point("Zero-Failure Quality Gate", "Code is only deployed if all 118 unit, integration, and E2E tests pass. If any test fails, deployment is automatically halted.")
    builder.space()

    builder.draw_question(16, "What is implemented in your Jenkinsfile?")
    builder.draw_answer_point("7-Stage Declarative Pipeline", "1. Checkout SCM, 2. Linting (flake8/eslint), 3. Unit Tests (pytest/coverage), 4. Security SAST (SonarQube scan), 5. Docker Build & Tag, 6. Kubernetes Staging Deployment, 7. Automated Healthcheck & Smoke Test.")
    builder.space()

    builder.draw_question(17, "Explain your Kubernetes (k8s/) and GitOps architecture.")
    builder.draw_answer_point("Manifest Inventory", "13 Kubernetes manifests in k8s/: Deployment, Service (ClusterIP & NodePort), Ingress, ConfigMaps, Secrets, PVCs for Postgres.")
    builder.draw_answer_point("Blue-Green Deployment", "Configured blue-green-deployment.yaml with Blue (v1.0.0) and Green (v2.0.0) pods. Traffic switches instantly by updating Service selector labels with zero downtime.")
    builder.draw_answer_point("Horizontal Pod Autoscaling (HPA)", "Auto-scales backend pods from 2 to 5 replicas based on 70% CPU threshold.")
    builder.draw_answer_point("GitOps with ArgoCD", "Declarative ArgoCD application (argocd-app.yaml) continuously reconciles cluster state against the GitHub Git repository with automated self-healing.")
    builder.space()

    builder.draw_question(18, "What do Terraform and Ansible do in your project?")
    builder.draw_answer_point("Terraform (IaC)", "Modular AWS infrastructure in terraform/: VPC, public/private subnets, Internet Gateway, Security Groups, and EC2/EKS compute clusters.")
    builder.draw_answer_point("Ansible (Config Mgmt)", "Automated playbooks in ansible/playbooks/: 01-docker-install.yml, 02-k8s-install.yml, 03-app-deploy.yml, and 04-system-hardening.yml (UFW firewall, SSH lockdown, non-root user).")
    builder.space()

    builder.draw_question(19, "How is Observability, Monitoring & DevSecOps handled?")
    builder.draw_answer_point("Prometheus & Grafana", "Prometheus scrapes /metrics; Grafana renders clinical dashboards (CPU usage, latency, 5xx rate, active sessions). Alert rules trigger on >80% CPU or 5xx spikes.")
    builder.draw_answer_point("Centralized Logging", "Loki stores logs streamed by Promtail agents from container runtimes.")
    builder.draw_answer_point("DevSecOps Scanning", "SonarQube performs static application security testing (SAST); Trivy scans Docker container images for CVE vulnerabilities.")
    builder.space()

    # ── SECTION 7: DEPLOYMENT DEFENSE & TROUBLESHOOTING ────────────────
    builder.draw_section_heading("Section 7: Live Cloud Deployment & Rapid Troubleshooting")

    builder.draw_question(20, "Explain your live deployment topology on Render and Vercel.")
    builder.draw_answer_point("Vercel Frontend", "Single Page Application (SPA) with automatic rewrites in vercel.json. Injected VITE_API_BASE_URL points to Render backend API.")
    builder.draw_answer_point("Render Backend", "Python 3 web service running Gunicorn WSGI. Build command runs pip install && python manage.py migrate.")
    builder.draw_answer_point("Render Database", "Managed PostgreSQL instance communicating over Render's private internal network.")
    builder.space()

    builder.draw_question(21, "What real deployment challenges did you encounter and how did you resolve them?")
    builder.draw_answer_point("Challenge 1: Database Loss on Restart", "SQLite lost data when Render restarted containers. Resolved by linking Managed Cloud PostgreSQL.")
    builder.draw_answer_point("Challenge 2: Missing Tables on New DB", "Fresh PostgreSQL lacked tables. Resolved by chaining python manage.py migrate into Render's Build Command.")
    builder.draw_answer_point("Challenge 3: Missing Demo Accounts on Blank DB", "Fresh DB had no Admin or Doctor. Resolved by creating custom seed_demo_data management command and an auto-seed hook on first admin login.")
    builder.draw_answer_point("Challenge 4: CORS Cross-Origin Block", "Vercel and Render are on different domains. Configured django-cors-headers with CORS_ALLOWED_ORIGINS and CORS_ALLOW_CREDENTIALS=True.")
    builder.space()

    builder.draw_question(22, "What are the live demo credentials for your presentation?")
    builder.draw_answer_point("👑 Admin Login", "admin@mediflow.ai | Password: Admin@123 (Full system control, doctor approvals, analytics)")
    builder.draw_answer_point("🩺 Doctor 1 (Cardiology)", "doctor@mediflow.ai | Password: Doctor@123 (Dr. Rajesh Sharma, approved)")
    builder.draw_answer_point("🩺 Doctor 2 (General)", "doctor.priya@mediflow.ai | Password: Doctor@123 (Dr. Priya Patel, approved)")
    builder.draw_answer_point("🧑‍🦱 Patient 1", "patient@mediflow.ai | Password: Patient@123 (Rahul Verma)")
    builder.draw_answer_point("🧑‍🦱 Patient 2", "patient.sneha@mediflow.ai | Password: Patient@123 (Sneha Kapoor)")
    builder.space()

    builder.save()

    # ── ALSO WRITE MARKDOWN VERSION ────────────────────────────────────
    with open(md_path, 'w', encoding='utf-8') as mf:
        mf.write("""# 🏥 MediFlow-AI — Complete Viva Defense & Examination Guide
**B.Tech CSE Capstone Project | ENSP461 DevOps & Automation Lab (100 Marks)**  
**Student:** Nishant | **Repository:** [github.com/Nishant607/MediFlow-AI](https://github.com/Nishant607/MediFlow-AI)  
**Live Frontend:** [https://medi-flow-ai-steel.vercel.app](https://medi-flow-ai-steel.vercel.app)  
**Live Backend API:** [https://mediflow-backend-j3yt.onrender.com/api/docs/](https://mediflow-backend-j3yt.onrender.com/api/docs/)

---

## 📌 Quick Summary Table

| Category | Technology Used | Deployment / Location |
|---|---|---|
| **Frontend** | React 18, Vite, Tailwind CSS, Framer Motion, Axios | Vercel Edge Network |
| **Backend API** | Django 5.2, Django REST Framework, Gunicorn, WhiteNoise | Render Web Service (Python 3.11) |
| **Database** | PostgreSQL (Production) / SQLite (Local Dev) | Render Managed PostgreSQL |
| **Authentication** | SimpleJWT (Access Token 60m, Refresh Token 7d), RBAC | Backend Middleware & Axios Interceptors |
| **Notifications** | Celery Tasks, Django Signals (`post_save`), HTML/Text Emails | In-App Bell + SMTP / Console Email |
| **AI Assistant** | RAG (Retrieval-Augmented Generation), TF-IDF, Groq LLM | Llama-3.3-70b-versatile + Pure-Python Fallback |
| **CI/CD** | GitHub Actions (118 Tests) & Jenkinsfile (7 Stages) | `.github/workflows/ci.yml` & `Jenkinsfile` |
| **Containerization** | Docker, Docker Compose | `Dockerfile`, `docker-compose.yml` |
| **Kubernetes** | 13 Manifests (Blue-Green, HPA 2-5, Ingress, ArgoCD) | `k8s/` |
| **IaC & Config** | Terraform (AWS VPC/EKS) & Ansible (4 Playbooks) | `terraform/` & `ansible/` |
| **Monitoring** | Prometheus, Grafana Dashboards, Loki, Promtail | `monitoring/` & `logging/` |

---

## 🌟 Section 1: Architecture & Project Overview

### Q1: What is MediFlow-AI and what problem does it solve?
* **English Answer:** MediFlow-AI is a full-stack, cloud-native hospital management and clinical assistant platform. It solves hospital operational bottlenecks by automating patient appointment booking, doctor schedule management, clinical prescriptions, digital billing, automated email notifications, and hospital policy retrieval using AI.
* **Hinglish/Quick Viva Tip:** *"Sir, yeh ek complete hospital automation system hai. Isme patient online appointment book karta hai, doctor prescription banata hai, dono ko automated email notifications jaate hain, aur AI assistant hospital manuals ko search karke queries answer karta hai."*

### Q2: Explain the 3-Tier Architecture of MediFlow-AI.
1. **Presentation Tier (Client):** React 18 SPA built with Vite and Tailwind CSS. Hosted on Vercel's global CDN for sub-second load times.
2. **Logic/Application Tier (Server):** Django 5.2 + DRF on Render. Handles business logic, JWT authentication, Celery async tasks, and RAG document search.
3. **Data Tier (Persistence):** Managed PostgreSQL database on Render. Local dev uses SQLite for zero-setup execution.

### Q3: Why Django + DRF over Node.js / Express?
* **Security Batteries:** Django comes built-in with protection against CSRF, SQL Injection, and Clickjacking.
* **Complex Data Modeling:** Django's ORM handles relational tables (User, Patient, Doctor, Appointment, Prescription, Bill, Notification) cleanly with migration versioning.
* **Native AI Ecosystem:** Python provides direct integration with Groq SDK, scikit-learn, pypdf, and numpy without external microservices.

---

## 🔐 Section 2: Authentication & Security

### Q4: How is Authentication implemented?
* We use **JSON Web Tokens (JWT)** via `djangorestframework-simplejwt`.
* User sends email + password to `/api/auth/login/`.
* Server returns an **Access Token (60 min)** and **Refresh Token (7 days)**.
* Custom claims embedded in token: `user_id`, `email`, `full_name`, and `role` (`patient`, `doctor`, `admin`).
* Frontend `axiosClient` attaches `Authorization: Bearer <token>` automatically on every request.

### Q5: How does Role-Based Access Control (RBAC) work?
* Enforced on backend using DRF permissions: `IsPatient`, `IsDoctor`, `IsApprovedDoctor`, `IsAdmin`.
* **Doctor Approval Security Gate:** Newly registered doctors have `is_approved=False`. They cannot see appointments or consultations until an Administrator explicitly approves them.

---

## 🗄️ Section 3: Database & 12-Factor Methodology

### Q6: Why switch from SQLite to PostgreSQL?
* **SQLite:** Great for local testing (`db.sqlite3`), but on Render's ephemeral containers, every redeploy wipes local disk files.
* **PostgreSQL:** Provides ACID compliance, multi-user concurrent connections, and permanent cloud persistence.
* **12-Factor App:** Configured via `DATABASE_URL` environment variable via `django-environ`. Zero passwords in source code!

### Q7: What happens if two patients book the same doctor slot at the same millisecond?
* Database-level protection: `models.UniqueConstraint(fields=['doctor', 'appointment_date', 'appointment_time'], condition=models.Q(status='SCHEDULED'))`.
* Wrapped inside `with transaction.atomic()`. If collision occurs, PostgreSQL throws `IntegrityError`, caught by DRF to return HTTP 400 *"This slot was just booked by someone else"*.

---

## 📩 Section 4: Notification System (Special Deep Dive!)

### Q8: What was used for the notification system?
* **Django Signals (`post_save` on Appointment):** Listens to booking/cancellation events.
* **Celery Distributed Tasks (`@shared_task`):** `send_appointment_booked_notification` and `send_appointment_reminders`.
* **Django Mail Subsystem:** `send_mail(..., html_message=...)` delivering responsive HTML email cards.

### Q9: What exact notifications are sent to Patient vs Doctor?
1. **Instant Booking Confirmation:**
   * **Patient gets:** Doctor Name & Specialization, Department, Date, Time Slot, Rs. 500 fee, Symptoms, Arrival instructions (15 min early), 24x7 Helpline (102), and portal link.
   * **Doctor gets:** Patient Name, Contact Phone, Email, Gender, Appointment Date/Time slot, Department, Chief complaint, and link to view Patient Charts.
2. **Next-Day Reminder Email:**
   * Automated reminder for tomorrow's scheduled slots: Patient gets arrival checklist; Doctor gets schedule summary.
3. **Cancellation & Invoice Emails:**
   * Immediate slot release notification upon cancellation; bill breakdown upon consultation completion.

---

## 🤖 Section 5: AI Clinical Assistant (RAG Pipeline)

### Q10: How does the AI Assistant work?
1. **Document Ingestion:** Admin uploads hospital guidelines/manuals (PDF or TXT). System chunks them into `DocumentChunk` records.
2. **Vector Retrieval:** User query is vectorized via TF-IDF (1-2 ngrams). Cosine similarity matches chunks against query. Top chunks above threshold (0.05) are retrieved.
3. **Context-Grounded Generation:** Prompt sent to Groq LLM (`llama-3.3-70b-versatile`) with retrieved clinical facts.
4. **Safety Guardrails:** If similarity is low, LLM is bypassed with safe fallback. Emergency keywords (chest pain, stroke) immediately trigger emergency 102 guidance.

### Q11: How did you fix the Windows DLL block on scipy/sklearn?
* Windows Defender Application Control was blocking `_flapack.pyd`.
* We wrote a **Pure-Python TF-IDF & Cosine Similarity fallback** in `retrieval.py` using native Python `math` and `collections.Counter`. The backend now runs with 0 crashes on any machine!

---

## 🚀 Section 6: DevOps, CI/CD, K8s & Cloud Deployment

### Q12: Explain your CI/CD Pipeline.
* **GitHub Actions (`.github/workflows/ci.yml`):** Runs on push/PR to `main`.
* Sets up Python 3.11, lints with `flake8`, and executes all **118 pytest automated tests** across all apps and E2E patient journeys.
* All 118 tests pass with 0 errors before code goes live.

### Q13: What Kubernetes & DevOps manifests exist in your repo?
* **Kubernetes (`k8s/`):** 13 manifests including Blue-Green Deployments, Horizontal Pod Autoscaler (HPA 2-5 replicas), Ingress, PVCs, and ArgoCD GitOps application.
* **Terraform (`terraform/`):** Modular AWS VPC, Subnets, Security Groups, and EKS/EC2 cluster automation.
* **Ansible (`ansible/`):** 4 Playbooks for Docker install, K8s bootstrap, app deployment, and security hardening.
* **Monitoring (`monitoring/`):** Prometheus scraping, Grafana dashboards, and alert rules.
* **Logging (`logging/`):** Loki and Promtail collectors.
* **Security (`security/`):** SonarQube SAST properties and Trivy container vulnerability scanner.

---

## 🔑 Section 7: Live Demo Credentials

| Role | Email | Password | Access |
|---|---|---|---|
| **👑 Admin** | `admin@mediflow.ai` | `Admin@123` | Full portal, doctor approvals, analytics |
| **🩺 Doctor 1** | `doctor@mediflow.ai` | `Doctor@123` | Dr. Rajesh Sharma (Cardiology) |
| **🩺 Doctor 2** | `doctor.priya@mediflow.ai` | `Doctor@123` | Dr. Priya Patel (General Medicine) |
| **🧑‍🦱 Patient 1** | `patient@mediflow.ai` | `Patient@123` | Rahul Verma |
| **🧑‍🦱 Patient 2** | `patient.sneha@mediflow.ai` | `Patient@123` | Sneha Kapoor |

---
*Created for MediFlow-AI Project Evaluation & Viva Defense.*
""")
    print(f"✓ Markdown Guide Generated successfully: {md_path}")

if __name__ == '__main__':
    generate_all()
