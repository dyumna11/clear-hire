import sys
import os
import subprocess
import time
import requests
import secrets
from datetime import datetime, timedelta, timezone

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.company import Company
from app.models.recruiter import Recruiter
from app.core.security import hash_password


def run_interview_tests():
    print("\n========================================================")
    print("      STARTING CLEARHIRE INTERVIEW FLOW TEST SUITE       ")
    print("========================================================\n")

    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    suffix = secrets.token_hex(4)
    recruiter_a_email = f"rec_interview_a_{suffix}@example.com"
    recruiter_b_email = f"rec_interview_b_{suffix}@example.com"
    password = "testpassword123"

    print("--- STEP 1: Seeding Test Companies and Recruiters ---")
    try:
        company_a = Company(name=f"Interview Corp A {suffix}", industry="Software")
        db.add(company_a)
        db.flush()

        rec_a = Recruiter(
            company_id=company_a.id,
            name="Recruiter Interview A",
            email=recruiter_a_email,
            password_hash=hash_password(password),
            role="recruiter"
        )
        db.add(rec_a)

        company_b = Company(name=f"Interview Corp B {suffix}", industry="Retail")
        db.add(company_b)
        db.flush()

        rec_b = Recruiter(
            company_id=company_b.id,
            name="Recruiter Interview B",
            email=recruiter_b_email,
            password_hash=hash_password(password),
            role="recruiter"
        )
        db.add(rec_b)
        db.commit()
        print(f"Created Recruiter A ({recruiter_a_email}) and Recruiter B ({recruiter_b_email})")
    except Exception as e:
        db.rollback()
        print(f"Seeding failed: {e}")
        sys.exit(1)
    finally:
        db.close()

    print("\n--- STEP 2: Launching Test Uvicorn Server ---")
    port = "8086"
    server_process = subprocess.Popen(
        ["./venv/bin/uvicorn", "app.main:app", "--port", port, "--host", "127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    time.sleep(3.0)
    base_url = f"http://127.0.0.1:{port}"

    try:
        # Check health
        health = requests.get(f"{base_url}/health")
        health.raise_for_status()
        print("Server is healthy on port", port)

        # Authenticate A
        resp_a = requests.post(f"{base_url}/auth/login", data={"username": recruiter_a_email, "password": password})
        resp_a.raise_for_status()
        token_a = resp_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # Authenticate B
        resp_b = requests.post(f"{base_url}/auth/login", data={"username": recruiter_b_email, "password": password})
        resp_b.raise_for_status()
        token_b = resp_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}
        print("Authentication successful for both recruiters.")

        print("\n--- STEP 3: Create Campaign and Candidate ---")
        camp_resp = requests.post(f"{base_url}/campaigns/", headers=headers_a, json={
            "title": "Senior Backend Distributed Systems Engineer",
            "department": "Engineering",
            "assessment_source": "ClearHire Technical Round",
            "job_description": "Architecting resilient distributed streaming pipelines and low-latency database systems using PostgreSQL, Kafka, and Redis in Python/Go.",
            "hiring_notes": "Look for deep knowledge of query indexing, transaction isolation levels, distributed cache invalidation, and concurrency control."
        })
        camp_resp.raise_for_status()
        campaign_a = camp_resp.json()
        campaign_id = campaign_a["id"]
        print(f"Campaign created (ID: {campaign_id}), initial rubric status: {campaign_a['rubric_status']}")

        # Candidate 1: Full multi-source (Resume + Assessment + Interview)
        cand1_resp = requests.post(f"{base_url}/candidates/", headers=headers_a, json={
            "campaign_id": campaign_id,
            "name": "Jordan Lee",
            "email": f"jordan_{suffix}@example.com",
            "resume_url": "https://example.com/jordan_resume.pdf"
        })
        cand1_resp.raise_for_status()
        cand1 = cand1_resp.json()
        cand1_id = cand1["id"]
        print(f"Candidate 1 created (ID: {cand1_id})")

        print("\n--- STEP 4: Negative Test - Analyze Interview Before Rubric Approval ---")
        sample_transcript = """Interviewer: Can you explain how you resolved the database bottlenecks in your previous job?
Candidate: We had high query latency on PostgreSQL. I ran EXPLAIN ANALYZE and discovered that a 15M row table was missing a composite index on (user_id, created_at). Adding that concurrently dropped query latency from 2200ms to 35ms.
Interviewer: How did you handle cache consistency with Redis?
Candidate: We implemented a write-through cache pattern with short TTLs and used Redis distributed locks to prevent stampedes."""

        int_create_resp = requests.post(f"{base_url}/interviews/", headers=headers_a, json={
            "candidate_id": cand1_id,
            "transcript": sample_transcript
        })
        int_create_resp.raise_for_status()
        interview1 = int_create_resp.json()
        interview1_id = interview1["id"]
        print(f"Interview 1 created (ID: {interview1_id}, status: {interview1['status']})")

        # Attempt to analyze before rubric approval
        unapproved_analyze_resp = requests.post(f"{base_url}/interviews/{interview1_id}/analyze", headers=headers_a)
        assert unapproved_analyze_resp.status_code == 400, f"Expected 400 when analyzing with unapproved rubric, got {unapproved_analyze_resp.status_code}"
        print("✓ Verified: Cannot analyze interview against unapproved rubric (400 Bad Request returned).")

        print("\n--- STEP 5: Generate and Approve Campaign Rubric ---")
        gen_rubric_resp = requests.post(f"{base_url}/campaigns/{campaign_id}/generate-rubric", headers=headers_a)
        gen_rubric_resp.raise_for_status()

        approve_resp = requests.post(f"{base_url}/campaigns/{campaign_id}/rubric/approve", headers=headers_a)
        approve_resp.raise_for_status()
        print("✓ Campaign rubric generated and approved.")

        print("\n--- STEP 6: Interview CRUD and Validation ---")
        # Validate min length check (< 10 chars should fail)
        short_resp = requests.post(f"{base_url}/interviews/", headers=headers_a, json={
            "candidate_id": cand1_id,
            "transcript": "short"
        })
        assert short_resp.status_code in [400, 422], f"Expected 400/422 for short transcript, got {short_resp.status_code}"
        print("✓ Verified: Transcript length validation enforced (< 10 chars rejected).")

        # Update interview transcript
        updated_transcript = sample_transcript + "\nInterviewer: Great. What about message broker scaling?\nCandidate: We used Apache Kafka partitions partitioned by customer key to preserve ordering."
        update_resp = requests.put(f"{base_url}/interviews/{interview1_id}", headers=headers_a, json={
            "transcript": updated_transcript
        })
        update_resp.raise_for_status()
        assert len(update_resp.json()["transcript"]) > len(sample_transcript)
        print("✓ Verified: Interview transcript updated.")

        print("\n--- STEP 7: AI Interview Analysis Against Approved Rubric ---")
        analyze_resp = requests.post(f"{base_url}/interviews/{interview1_id}/analyze", headers=headers_a)
        analyze_resp.raise_for_status()
        analyzed_interview = analyze_resp.json()
        assert analyzed_interview["status"] == "analyzed"
        assert analyzed_interview["interview_analysis"] is not None
        analysis = analyzed_interview["interview_analysis"]
        print(f"✓ AI Interview Analysis completed!")
        print(f"  - Interview Score: {analysis.get('interview_score')}/100")
        print(f"  - Technical: {analysis.get('technical_rating')}/10, Problem Solving: {analysis.get('problem_solving_rating')}/10, Comm: {analysis.get('communication_rating')}/10")
        print(f"  - Skills Demonstrated: {analysis.get('skills_demonstrated')}")
        print(f"  - Evidence Points count: {len(analysis.get('evidence', []))}")
        assert len(analysis.get("evidence", [])) > 0, "Expected evidence items extracted from transcript"

        print("\n--- STEP 8: Multi-Source Evaluation Synthesis ---")
        # Add assessment score for Candidate 1
        assess1_resp = requests.post(f"{base_url}/assessments/", headers=headers_a, json={
            "candidate_id": cand1_id,
            "assessment_round": "Technical Coding Round",
            "assessment_source": "Offline",
            "coding_score": 88,
            "mcq_score": 90,
            "problem_solving_score": 85,
            "communication_score": 80
        })
        assess1_resp.raise_for_status()
        assess1 = assess1_resp.json()
        assess1_id = assess1["id"]
        print(f"Assessment added for Candidate 1 (ID: {assess1_id}, coding: 88)")

        # Generate Multi-Source Evaluation for Candidate 1 (Resume + Assessment + Interview)
        eval_resp = requests.post(f"{base_url}/evaluations/", headers=headers_a, json={
            "candidate_id": cand1_id,
            "assessment_id": assess1_id,
            "interview_id": interview1_id
        })
        eval_resp.raise_for_status()
        eval1 = eval_resp.json()
        print(f"✓ Multi-source evaluation generated:")
        print(f"  - Recommendation: {eval1['recommendation']}")
        print(f"  - Confidence: {eval1['confidence_score']}%")
        print(f"  - Sources Used: {eval1.get('sources_used')}")
        print(f"  - Mandatory Requirements Met: {eval1['mandatory_requirements_met']}")
        assert "Interview" in eval1.get("sources_used", []), "Expected 'Interview' in sources_used"
        assert "Assessment" in eval1.get("sources_used", []), "Expected 'Assessment' in sources_used"

        print("\n--- STEP 9: Interview-Only Candidate Evaluation (Resume + Interview) ---")
        # Candidate 2: has interview but NO assessment
        cand2_resp = requests.post(f"{base_url}/candidates/", headers=headers_a, json={
            "campaign_id": campaign_id,
            "name": "Morgan Taylor",
            "email": f"morgan_{suffix}@example.com",
            "resume_url": "https://example.com/morgan_resume.pdf"
        })
        cand2_resp.raise_for_status()
        cand2_id = cand2_resp.json()["id"]

        int2_resp = requests.post(f"{base_url}/interviews/", headers=headers_a, json={
            "candidate_id": cand2_id,
            "transcript": "Interviewer: Tell us about your frontend engineering background.\nCandidate: I have built enterprise React and TypeScript dashboards with stateful WebSocket real-time feeds."
        })
        int2_resp.raise_for_status()
        int2_id = int2_resp.json()["id"]

        # Run analysis on Interview 2
        requests.post(f"{base_url}/interviews/{int2_id}/analyze", headers=headers_a).raise_for_status()

        # Evaluate Candidate 2 without assessment_id
        eval2_resp = requests.post(f"{base_url}/evaluations/", headers=headers_a, json={
            "candidate_id": cand2_id,
            "interview_id": int2_id
        })
        eval2_resp.raise_for_status()
        eval2 = eval2_resp.json()
        print(f"✓ Interview-only evaluation generated:")
        print(f"  - Sources Used: {eval2.get('sources_used')}")
        assert "Interview" in eval2.get("sources_used", []), "Expected 'Interview' in sources_used"
        assert eval2["assessment_id"] is None, "Expected assessment_id to be None"

        print("\n--- STEP 10: Hard Threshold Guardrail Enforcement ---")
        # Update rubric to require minimum coding score = 85
        rubric_payload = {
            "weights": {"technical": 40, "problem_solving": 30, "communication": 15, "projects": 15},
            "minimum_scores": {"coding": 85, "overall": 80},
            "mandatory_skills": ["Python", "PostgreSQL"],
            "preferred_skills": ["Kafka", "Redis"],
            "evaluation_guidelines": "Strict threshold on coding score."
        }
        update_rubric_resp = requests.put(f"{base_url}/campaigns/{campaign_id}/rubric", headers=headers_a, json=rubric_payload)
        update_rubric_resp.raise_for_status()

        # Re-approve rubric
        approve_resp = requests.post(f"{base_url}/campaigns/{campaign_id}/rubric/approve", headers=headers_a)
        approve_resp.raise_for_status()
        print("Rubric updated with strict min_coding_score = 85 and re-approved.")

        # Candidate 3: Fails coding threshold (score: 60), but has an exceptional interview
        cand3_resp = requests.post(f"{base_url}/candidates/", headers=headers_a, json={
            "campaign_id": campaign_id,
            "name": "Sam LowCoding HighInterview",
            "email": f"sam_{suffix}@example.com"
        })
        cand3_resp.raise_for_status()
        cand3_id = cand3_resp.json()["id"]

        assess3_resp = requests.post(f"{base_url}/assessments/", headers=headers_a, json={
            "candidate_id": cand3_id,
            "assessment_round": "Coding",
            "assessment_source": "Offline",
            "coding_score": 60,  # Fails 85 threshold!
            "mcq_score": 80,
            "problem_solving_score": 75,
            "communication_score": 90
        })
        assess3_resp.raise_for_status()
        assess3_id = assess3_resp.json()["id"]

        int3_resp = requests.post(f"{base_url}/interviews/", headers=headers_a, json={
            "candidate_id": cand3_id,
            "transcript": "Interviewer: Tell us your architectural philosophy.\nCandidate: Exceptional communication, clean code, distributed architectures, high throughput systems design."
        })
        int3_resp.raise_for_status()
        int3_id = int3_resp.json()["id"]
        requests.post(f"{base_url}/interviews/{int3_id}/analyze", headers=headers_a).raise_for_status()

        eval3_resp = requests.post(f"{base_url}/evaluations/", headers=headers_a, json={
            "candidate_id": cand3_id,
            "assessment_id": assess3_id,
            "interview_id": int3_id
        })
        eval3_resp.raise_for_status()
        eval3 = eval3_resp.json()
        print(f"Candidate 3 (Coding 60 vs Threshold 85, strong interview):")
        print(f"  - Mandatory Requirements Met: {eval3['mandatory_requirements_met']}")
        print(f"  - Recommendation: {eval3['recommendation']}")
        assert eval3["mandatory_requirements_met"] is False, "Hard constraint violated! mandatory_requirements_met must be False"
        print("✓ Verified: Hard rubric threshold enforced (mandatory_requirements_met is False despite strong interview).")

        print("\n--- STEP 11: Multi-Tenancy / Company Authorization Isolation ---")
        # Recruiter B (Company B) attempts to access Recruiter A's interview
        b_access_resp = requests.get(f"{base_url}/interviews/{interview1_id}", headers=headers_b)
        assert b_access_resp.status_code == 404, f"Expected 404 for cross-company interview access, got {b_access_resp.status_code}"
        
        b_delete_resp = requests.delete(f"{base_url}/interviews/{interview1_id}", headers=headers_b)
        assert b_delete_resp.status_code == 404, f"Expected 404 for cross-company interview delete, got {b_delete_resp.status_code}"
        print("✓ Verified: Cross-company access is strictly isolated (returns 404).")

        print("\n--- STEP 12: Candidate Portal & Safe Sharing Verification ---")
        # Generate feedback token for Candidate 1
        token_resp = requests.post(f"{base_url}/assessments/{assess1_id}/feedback-token", headers=headers_a)
        token_resp.raise_for_status()
        candidate_token = token_resp.json()["token"]
        print(f"Generated feedback token: {candidate_token[:8]}...")

        # Access candidate portal endpoint
        portal_resp = requests.get(f"{base_url}/candidate/assessments/{assess1_id}/feedback?token={candidate_token}")
        portal_resp.raise_for_status()
        portal_data = portal_resp.json()

        print("Candidate Portal Data Received:")
        print(f"  - Sources Evaluated: {portal_data.get('sources_evaluated')}")
        print(f"  - Overall Score: {portal_data.get('overall_score')}")
        print(f"  - Has Interview Feedback: {portal_data.get('interview_feedback') is not None}")

        # Check candidate-safe interview insights
        if portal_data.get("interview_feedback"):
            if_feedback = portal_data["interview_feedback"]
            print(f"  - Safe Communication Feedback: {if_feedback.get('communication_feedback')}")
            print(f"  - Safe Problem Solving Feedback: {if_feedback.get('problem_solving_feedback')}")
            print(f"  - Skills Demonstrated: {if_feedback.get('skills_demonstrated')}")

        # Strict confidentiality leak checks
        raw_json = portal_resp.text.lower()
        assert "recommendation" not in raw_json or '"recommendation"' not in raw_json, "CONFIDENTIAL LEAK: 'recommendation' found in candidate portal!"
        assert "confidence_score" not in raw_json, "CONFIDENTIAL LEAK: 'confidence_score' found in candidate portal!"
        assert "reasoning" not in raw_json, "CONFIDENTIAL LEAK: 'reasoning' found in candidate portal!"
        assert "min_coding_score" not in raw_json, "CONFIDENTIAL LEAK: 'min_coding_score' found in candidate portal!"
        print("✓ Verified: Candidate portal strictly protects confidential recruiter notes, recommendations, and rubric thresholds.")

        print("\n========================================================")
        print("  ALL INTERVIEW EVALUATION EVIDENCE TESTS PASSED (100%)  ")
        print("========================================================\n")

    finally:
        server_process.terminate()
        server_process.wait()


if __name__ == "__main__":
    run_interview_tests()
