# 🏥 MediFlow-AI — Complete Viva Defense & Examination Guide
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
