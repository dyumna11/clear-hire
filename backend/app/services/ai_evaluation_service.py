import json
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.core.config import settings
from app.models.assessment import Assessment

# Initialize client
client = genai.Client(api_key=settings.GEMINI_API_KEY)

class RubricWeights(BaseModel):
    technical: int = Field(..., description="Weight for technical skills (0-100)")
    problem_solving: int = Field(..., description="Weight for problem solving skills (0-100)")
    communication: int = Field(..., description="Weight for communication skills (0-100)")
    projects: int = Field(..., description="Weight for project experience (0-100)")

class RubricMinimumScores(BaseModel):
    coding: int = Field(..., description="Minimum coding score required")
    overall: int = Field(..., description="Minimum overall score required")

class CampaignRubric(BaseModel):
    weights: RubricWeights
    minimum_scores: RubricMinimumScores
    mandatory_skills: list[str] = Field(..., description="List of mandatory skills required for the job")
    preferred_skills: list[str] = Field(..., description="List of preferred/nice-to-have skills for the job")
    evaluation_guidelines: str = Field(..., description="Specific guidelines or priorities for evaluating candidates based on hiring notes and JD")

class EvaluationResult(BaseModel):
    technical_rating: int = Field(..., description="Technical rating of the candidate from 1 to 10")
    problem_solving_rating: int = Field(..., description="Problem solving rating of the candidate from 1 to 10")
    communication_rating: int = Field(..., description="Communication rating of the candidate from 1 to 10")
    strengths: str = Field(..., description="Key technical/professional strengths of the candidate")
    weaknesses: str = Field(..., description="Key areas of improvement for the candidate")
    recommendation: str = Field(..., description="Recommendation (e.g. Hire, No Hire, Borderline)")
    reasoning: str = Field(..., description="Detailed explanation/reasoning of the assessment for the recruiter")
    confidence_score: int = Field(..., description="Confidence score in the evaluation, percentage from 0 to 100")
    match_percentage: int = Field(..., description="Percentage match of the candidate against the hiring rubric, 0 to 100")
    matched_skills: list[str] = Field(..., description="List of candidate's skills that match the rubric")
    missing_skills: list[str] = Field(..., description="List of required or preferred skills missing from the candidate's profile")
    mandatory_requirements_met: bool = Field(..., description="Whether the candidate met all mandatory requirements from the rubric")
    personalized_feedback: str = Field(..., description="Constructive, candidate-friendly feedback focusing ONLY on their own performance. DO NOT mention recruiter-only metrics, confidence, rankings, internal guidelines, internal rubric thresholds, or internal recommendations.")
    suggested_topics: list[str] = Field(..., description="Suggested learning/improvement topics for the candidate to improve their skills")

def _call_gemini_with_fallback(prompt: str, schema):
    models_to_try = [
        "gemini-2.5-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
    ]
    
    last_exception = None
    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                )
            )
            return json.loads(response.text.strip())
        except Exception as e:
            last_exception = e
            continue
            
    if last_exception:
        raise last_exception

def generate_rubric_jd_only(job_description: str) -> dict:
    prompt = f"""
You are a Senior Technical Recruiter.
Analyze the following Job Description (JD) to construct a structured hiring rubric for candidate evaluations.

Job Description:
{job_description}

Ensure the weights (technical, problem_solving, communication, projects) sum up to exactly 100.
Determine appropriate minimum scores (coding, overall) based on the JD seniority and requirements.
Extract mandatory skills (e.g. required languages, core concepts) and preferred skills (nice-to-have).
Provide detailed evaluation guidelines summarizing technical priorities, experience requirements, assessment priorities, and mandatory/preferred requirements.
"""
    return _call_gemini_with_fallback(prompt, CampaignRubric)

def generate_rubric_jd_and_manual(job_description: str, evaluation_parameters: dict) -> dict:
    prompt = f"""
You are a Senior Technical Recruiter.
Analyze the following Job Description (JD) and the recruiter's manually defined evaluation parameters to construct a structured hiring rubric.

Job Description:
{job_description}

Recruiter Authoritative Parameters:
{json.dumps(evaluation_parameters, indent=2)}

CRITICAL INSTRUCTION:
You must use the Recruiter's parameters as authoritative. Specifically:
- If recruiter specified weights, use them exactly. Do not change them.
- If recruiter specified minimum_scores, use them exactly.
- If recruiter specified mandatory_skills or preferred_skills, include them. You may use the Job Description to add additional skills or details, but do not remove or contradict the recruiter's specified parameters.
- Use the Job Description to fill in any missing information and write comprehensive evaluation guidelines.
- Ensure the final weights (technical, problem_solving, communication, projects) sum up to exactly 100.
"""
    return _call_gemini_with_fallback(prompt, CampaignRubric)

def generate_rubric_manual_only(evaluation_parameters: dict) -> dict:
    weights = evaluation_parameters.get("weights", {"technical": 25, "problem_solving": 25, "communication": 25, "projects": 25})
    minimum_scores = evaluation_parameters.get("minimum_scores", {"coding": 0, "overall": 0})
    mandatory_skills = evaluation_parameters.get("mandatory_skills", [])
    preferred_skills = evaluation_parameters.get("preferred_skills", [])
    
    # simple adjustment to make weights sum to 100
    total_weight = sum(weights.values())
    if total_weight != 100:
        keys = list(weights.keys())
        if keys:
            weights[keys[0]] += (100 - total_weight)
            
    return {
        "weights": weights,
        "minimum_scores": minimum_scores,
        "mandatory_skills": mandatory_skills,
        "preferred_skills": preferred_skills,
        "evaluation_guidelines": "Evaluate candidate according to manual parameters provided by recruiter."
    }

def generate_evaluation(assessment: Assessment):
    candidate = assessment.candidate
    if not candidate:
        raise ValueError("Assessment does not have an associated candidate.")
    
    campaign = candidate.campaign
    if not campaign:
        raise ValueError("Candidate is not associated with any campaign.")
        
    rubric = campaign.evaluation_rubric
    if not rubric:
        raise ValueError("Evaluation rubric has not been generated for this campaign yet. Please generate the rubric first.")
        
    if campaign.rubric_status != "approved":
        raise ValueError("Rubric not approved")

    prompt = f"""
You are an experienced technical recruiter evaluating a candidate for the following campaign.

Job Description:
{campaign.job_description or "Not Provided"}

Recruiter Hiring Notes:
{campaign.hiring_notes or "Not Provided"}

Approved Hiring Rubric:
{json.dumps(rubric, indent=2)}

Assessment Scores:
- Coding Score: {assessment.coding_score}
- MCQ Score: {assessment.mcq_score}
- Problem Solving Score: {assessment.problem_solving_score}
- Communication Score: {assessment.communication_score}
- Overall Score: {assessment.overall_score}

Candidate Information:
- Name: {candidate.name}
- Email: {candidate.email}
- Resume URL: {candidate.resume_url or "Not Provided"}

INSTRUCTIONS:
1. Evaluate this candidate ONLY according to the approved hiring rubric.
2. Do not invent hiring requirements.
3. Use only the approved hiring rubric.
4. If a mandatory requirement is not satisfied, clearly identify it.
5. Separate objective assessment performance from the final recommendation.
6. Generate constructive, candidate-friendly feedback (personalized_feedback and suggested_topics) based ONLY on their own performance.
7. Candidate feedback must NOT see recruiter hiring notes, internal thresholds, confidential company guidelines, other candidates, ranking, internal recommendation, confidence score, internal rubric, or recruiter-only reasoning. Focus purely on their score and constructive ways to improve.
"""
    return _call_gemini_with_fallback(prompt, EvaluationResult)

class GeneratedQuestion(BaseModel):
    question_type: str = Field(..., description="Type of question: Technical question, Debugging question, Deeper follow-up question, or Skill-validation question")
    question_text: str = Field(..., description="The actual question to ask the candidate")
    why_this_question: str = Field(..., description="Explanation of why this question is being asked, explicitly referring to the candidate's actual assessment performance (e.g. scored 70% in graph traversal, failed 2/10 test cases, etc.)")


class InterviewQuestionsResult(BaseModel):
    questions: list[GeneratedQuestion]


class RecruiterReportRating(BaseModel):
    technical_strength: str = Field(..., description="Technical assessment level, e.g. Strong, Moderate, Weak")
    problem_solving: str = Field(..., description="Problem solving level, e.g. Strong, Moderate, Weak")
    sql: str = Field(..., description="SQL level, e.g. Excellent, Moderate, Weak")
    algorithms: str = Field(..., description="Algorithms level, e.g. Excellent, Moderate, Weak")


class TraceableEvidence(BaseModel):
    point: str = Field(..., description="A key recommendation/statement")
    evidence: str = Field(..., description="Traceable evidence from the assessment data supporting the point (e.g. scored 95% in SQL and passed 10/10 test cases)")


class RecruiterReportResult(BaseModel):
    overall_recommendation: str = Field(..., description="Recommendation (e.g. Proceed to Technical Interview, Borderline, Reject)")
    ratings: RecruiterReportRating
    strengths: list[str] = Field(..., description="Key strengths found in assessment")
    areas_for_validation: list[str] = Field(..., description="Key areas of validation for the recruiter")
    suggested_interview_focus: list[str] = Field(..., description="Suggested focus topics for the interview based on the assessment performance")
    evidence_points: list[TraceableEvidence] = Field(..., description="Traceable evidence linking evaluation points to concrete assessment metrics")


def generate_external_evaluation(assessment: Assessment, external_assessment):
    candidate = assessment.candidate
    if not candidate:
        raise ValueError("Assessment does not have an associated candidate.")
    
    campaign = candidate.campaign
    if not campaign:
        raise ValueError("Candidate is not associated with any campaign.")
        
    rubric = campaign.evaluation_rubric
    if not rubric:
        raise ValueError("Evaluation rubric has not been generated for this campaign yet. Please generate the rubric first.")
        
    if campaign.rubric_status != "approved":
        raise ValueError("Rubric not approved")

    prompt = f"""
You are an experienced technical recruiter evaluating a candidate for the following campaign.
We have imported an external coding assessment (HackerRank) showing question-level data.

Job Description:
{campaign.job_description or "Not Provided"}

Recruiter Hiring Notes:
{campaign.hiring_notes or "Not Provided"}

Approved Hiring Rubric:
{json.dumps(rubric, indent=2)}

External Coding Assessment Details:
- Candidate Name: {external_assessment.candidate_name}
- Assessment Name: {external_assessment.assessment_name}
- Overall Score: {external_assessment.overall_score}%
- Question-level Performance:
{json.dumps(external_assessment.questions, indent=2)}

INSTRUCTIONS:
1. Evaluate this candidate ONLY according to the approved hiring rubric.
2. Separate objective assessment performance from the final recommendation.
3. Calculate technical_rating, problem_solving_rating, and communication_rating (from 1 to 10) based on the evidence.
4. Highlight strengths and weaknesses relative to the rubric requirements.
5. Identify any missing rubric skills or mandatory requirements not met.
6. Generate constructive, candidate-friendly feedback (personalized_feedback and suggested_topics) based ONLY on their own performance.
7. Candidate feedback must NOT see recruiter hiring notes, internal thresholds, confidential company guidelines, other candidates, ranking, internal recommendation, confidence score, internal rubric, or recruiter-only reasoning. Focus purely on their score and constructive ways to improve.
"""
    return _call_gemini_with_fallback(prompt, EvaluationResult)


def generate_interview_questions(assessment: Assessment, external_assessment) -> dict:
    prompt = f"""
You are an expert technical interviewer.
Analyze the candidate's performance on the external technical assessment (HackerRank) and generate personalized interview questions to investigate their reasoning, problem solving, and debugging abilities during the upcoming technical interview.

Candidate Name: {external_assessment.candidate_name}
Assessment Name: {external_assessment.assessment_name}
Overall Score: {external_assessment.overall_score}%
Question details:
{json.dumps(external_assessment.questions, indent=2)}

INSTRUCTIONS:
1. Focus questions on areas of lower performance, incorrect test cases, or slow time taken in specific skills.
2. Generate a mixture of: Technical question, Debugging question, Deeper follow-up question, and Skill-validation question.
3. Every question must have a 'why_this_question' field explaining the exact data point from the assessment that triggered it (e.g. 'Candidate scored 70% in Algorithms and passed 8/10 test cases').
"""
    return _call_gemini_with_fallback(prompt, InterviewQuestionsResult)


def generate_recruiter_report(assessment: Assessment, external_assessment) -> dict:
    prompt = f"""
You are an expert technical recruiter.
Create an evidence-based recruiter report for the following candidate based on their external assessment performance.

Candidate Name: {external_assessment.candidate_name}
Assessment Name: {external_assessment.assessment_name}
Overall Score: {external_assessment.overall_score}%
Question details:
{json.dumps(external_assessment.questions, indent=2)}

INSTRUCTIONS:
1. Provide an overall recommendation and fill in the ratings for technical, problem-solving, SQL, and algorithms.
2. List key strengths and areas for validation.
3. For every key point, provide direct traceable evidence from the assessment data (e.g. 'Candidate scored 95% in SQL and passed 10/10 test cases'). Do not make unsupported general statements.
"""
    return _call_gemini_with_fallback(prompt, RecruiterReportResult)


class GeminiInterviewEvidence(BaseModel):
    competency: str = Field(..., description="The competency being evaluated against the approved rubric, e.g. Algorithms, System Design, Communication, Problem Decomposition")
    observation: str = Field(..., description="Direct observation or quote from the interview transcript")
    assessment: str = Field(..., description="Assessment status: 'demonstrated', 'not demonstrated', or 'insufficient evidence'")


class GeminiInterviewAnalysis(BaseModel):
    technical_rating: int = Field(..., ge=1, le=10, description="Technical rating from 1 to 10 based on evidence")
    problem_solving_rating: int = Field(..., ge=1, le=10, description="Problem solving rating from 1 to 10 based on evidence")
    communication_rating: int = Field(..., ge=1, le=10, description="Communication rating from 1 to 10 based on evidence")
    role_fit_rating: int = Field(..., ge=1, le=10, description="Role fit rating from 1 to 10 based on role requirements in JD and rubric")
    overall_interview_score: int = Field(..., ge=0, le=100, description="Overall interview score from 0 to 100")
    strengths: list[str] = Field(..., description="List of clear, evidence-backed strengths observed")
    areas_to_improve: list[str] = Field(..., description="List of constructive areas to improve")
    skills_demonstrated: list[str] = Field(..., description="List of specific skills clearly demonstrated in transcript")
    skills_not_demonstrated: list[str] = Field(..., description="List of skills that were not demonstrated or had insufficient evidence")
    evidence: list[GeminiInterviewEvidence] = Field(..., description="Evidence items linking observations to competencies")
    concerns: list[str] = Field(..., description="Potential concerns or risks for the recruiter to review")
    follow_up_questions: list[str] = Field(..., description="Targeted follow-up questions to explore in future rounds or reference checks")
    summary: str = Field(..., description="Executive summary of the candidate's interview performance")


def generate_interview_analysis(interview, campaign, candidate, assessments=None) -> dict:
    rubric = campaign.evaluation_rubric
    if not rubric:
        raise ValueError("Evaluation rubric has not been generated for this campaign yet. Please generate the rubric first.")
    if campaign.rubric_status != "approved":
        raise ValueError("Rubric has not been approved yet.")

    assessment_context = "No previous assessment scores recorded."
    if assessments and len(assessments) > 0:
        latest = assessments[0]
        assessment_context = f"""
Existing Assessment Performance:
- Round: {latest.assessment_round}
- Coding Score: {latest.coding_score}
- MCQ Score: {latest.mcq_score}
- Problem Solving Score: {latest.problem_solving_score}
- Communication Score: {latest.communication_score}
- Overall Score: {latest.overall_score}
"""

    prompt = f"""
You are an expert technical interviewer and evaluator at ClearHire.
Evaluate the candidate's interview transcript strictly against the APPROVED ROLE-SPECIFIC HIRING RUBRIC.

Job Description:
{campaign.job_description or "Not Provided"}

Recruiter Hiring Notes:
{campaign.hiring_notes or "Not Provided"}

Approved Hiring Rubric:
{json.dumps(rubric, indent=2)}

Candidate Information:
- Name: {candidate.name}
- Email: {candidate.email}
- Resume URL: {candidate.resume_url or "Not Provided"}

{assessment_context}

Interview Metadata:
- Interview Type: {getattr(interview, "interview_type", "Other") or "Other"}
- Interview Date: {getattr(interview, "interview_date", None) or "Not Specified"}

Interview Transcript:
\"\"\"
{interview.transcript}
\"\"\"

CRITICAL EVALUATION INSTRUCTIONS:
1. Ground every claim directly in the evidence from the interview transcript.
2. DO NOT make unsupported claims or invent evidence.
3. If the transcript does not contain evidence for a rubric competency, explicitly state that evidence was 'insufficient evidence' rather than assuming or inventing.
4. Distinguish clearly between:
   - 'demonstrated' (candidate gave clear evidence, correct explanation, or concrete past experience)
   - 'not demonstrated' (candidate struggled, gave an incorrect explanation, or failed to answer)
   - 'insufficient evidence' (competency was not asked about or discussed in this transcript)
5. Calculate ratings from 1 to 10 for technical, problem solving, communication, and role fit, and an overall interview score from 0 to 100 based on the rubric weights.
6. Identify specific skills demonstrated and skills not demonstrated relative to the rubric's mandatory and preferred skills.
7. Provide constructive, targeted follow-up questions for the recruiter to probe in subsequent rounds.
8. Identify any concerns or inconsistencies observed in the discussion.
"""
    return _call_gemini_with_fallback(prompt, GeminiInterviewAnalysis)


class EvidenceSummaryItem(BaseModel):
    source: str = Field(..., description="Evidence source: Resume, Assessment, or Interview")
    point: str = Field(..., description="Key observation or score")
    detail: str = Field(..., description="Direct supporting detail or metrics")


class MultiSourceEvaluationResult(BaseModel):
    technical_rating: int = Field(..., ge=1, le=10, description="Technical rating from 1 to 10 synthesized across available sources")
    problem_solving_rating: int = Field(..., ge=1, le=10, description="Problem solving rating from 1 to 10 synthesized across available sources")
    communication_rating: int = Field(..., ge=1, le=10, description="Communication rating from 1 to 10 synthesized across available sources")
    strengths: str = Field(..., description="Comprehensive strengths identified from the evidence")
    weaknesses: str = Field(..., description="Comprehensive areas for improvement identified from the evidence")
    recommendation: str = Field(..., description="Recommendation (e.g. Hire, No Hire, Borderline)")
    reasoning: str = Field(..., description="Detailed explanation/reasoning of the evaluation for the recruiter")
    confidence_score: int = Field(..., ge=0, le=100, description="Confidence score in the evaluation, percentage from 0 to 100")
    match_percentage: int = Field(..., ge=0, le=100, description="Percentage match against the hiring rubric, 0 to 100")
    matched_skills: list[str] = Field(..., description="List of candidate's skills that match the rubric")
    missing_skills: list[str] = Field(..., description="List of required or preferred skills missing from the candidate's profile")
    mandatory_requirements_met: bool = Field(..., description="Whether the candidate met all mandatory requirements and minimum score thresholds from the rubric")
    sources_used: list[str] = Field(..., description="List of evidence sources included in this evaluation: e.g. Resume, Assessment, Interview")
    evidence_summary: list[EvidenceSummaryItem] = Field(..., description="Traceable evidence items broken down by source")
    personalized_feedback: str = Field(..., description="Constructive, candidate-friendly feedback focusing ONLY on their own performance. DO NOT mention recruiter-only metrics, confidence, rankings, internal guidelines, internal rubric thresholds, or internal recommendations.")
    suggested_topics: list[str] = Field(..., description="Suggested learning/improvement topics for the candidate to improve their skills")


def generate_multi_source_evaluation(campaign, candidate, assessments=None, interviews=None) -> dict:
    rubric = campaign.evaluation_rubric
    if not rubric:
        raise ValueError("Evaluation rubric has not been generated for this campaign yet. Please generate the rubric first.")
    if campaign.rubric_status != "approved":
        raise ValueError("Rubric has not been approved yet.")

    sources_available = []
    if candidate.resume_url:
        sources_available.append("Resume")

    assessment_section = "No assessment evidence available."
    if assessments and len(assessments) > 0:
        sources_available.append("Assessment")
        assess_details = []
        for a in assessments:
            assess_details.append(
                f"- Round: {a.assessment_round} (Source: {a.assessment_source})\n"
                f"  Scores: Coding={a.coding_score}, MCQ={a.mcq_score}, ProblemSolving={a.problem_solving_score}, Comm={a.communication_score}, Overall={a.overall_score}"
            )
        assessment_section = "Assessment Data:\n" + "\n".join(assess_details)

    interview_section = "No interview evidence available."
    if interviews and len(interviews) > 0:
        sources_available.append("Interview")
        evaluated_rounds = [i for i in interviews if i.status == "analyzed" and i.interview_analysis]
        pending_rounds = [i for i in interviews if i not in evaluated_rounds]
        int_details = []
        for i in interviews:
            r_type = getattr(i, "interview_type", "Other") or "Other"
            r_date = getattr(i, "interview_date", None) or "Date not specified"
            analysis_str = json.dumps(i.interview_analysis, indent=2) if i.interview_analysis else "PENDING EVALUATION (not yet analyzed)"
            int_details.append(
                f"- Round #{i.id} [{r_type}] ({r_date}) — Status: {i.status}:\n"
                f"  Individual Round Analysis: {analysis_str}\n"
                f"  Transcript Excerpt:\n  \"\"\"\n  {i.transcript[:1500]}...\n  \"\"\""
            )
        round_status_header = (
            f"Interview Rounds Summary: {len(evaluated_rounds)} of {len(interviews)} evaluated"
            + (f", {len(pending_rounds)} still pending evaluation." if pending_rounds else ".")
        )
        interview_section = f"Interview Evidence:\n{round_status_header}\n" + "\n".join(int_details)

    prompt = f"""
You are an expert technical hiring evaluator at ClearHire synthesizing multiple evaluation sources.
Evaluate the candidate strictly against the APPROVED ROLE-SPECIFIC HIRING RUBRIC using ONLY the available sources.

Job Description:
{campaign.job_description or "Not Provided"}

Recruiter Hiring Notes:
{campaign.hiring_notes or "Not Provided"}

Approved Hiring Rubric:
{json.dumps(rubric, indent=2)}

Candidate Profile:
- Name: {candidate.name}
- Email: {candidate.email}
- Resume URL: {candidate.resume_url or "Not Provided"}

Available Evidence Sources for this Candidate: {', '.join(sources_available)}

{assessment_section}

{interview_section}

CRITICAL INSTRUCTIONS:
1. Evaluate ONLY according to the approved hiring rubric.
2. Adapt gracefully to whichever sources are present ({', '.join(sources_available)}). Do not assume missing sources are zero or disqualified unless rubric explicitly requires them.
3. HARD REQUIREMENT PROTECTION:
   Recruiter-defined rubric minimum score thresholds (e.g. minimum coding score, minimum overall score) are strict requirements.
   A strong interview MUST NOT cause you to silently ignore or pass a candidate who fails an objective assessment threshold.
   If any minimum score requirement is not met, set mandatory_requirements_met = false, and document the deficiency in weaknesses and reasoning.
4. Clearly distinguish in the recruiter report:
   - EVIDENCE: concrete scores, observations, and discussion points from available sources.
   - AI INTERPRETATION: match percentage against rubric, matched and missing skills.
   - RECOMMENDATION: final hiring recommendation (Hire, Borderline, No Hire).
   Remember: The recruiter remains the final decision-maker.
5. In evidence_summary, list traceable findings for each available source (e.g. Source: 'Assessment', Point: 'Coding score', Detail: 'Scored 85/100'; Source: 'Interview', Point: 'DSA Knowledge', Detail: 'Explained Dijkstra algorithm with O((V+E)logV) complexity').
6. MULTI-ROUND INTERVIEW SYNTHESIS: Consider ALL completed interview rounds according to their relevance (e.g., Technical / System Design rounds carry more weight on technical depth; HR / Behavioural rounds on communication and role fit). DO NOT simply average round scores blindly — highlight score divergence or weak rounds explicitly, and clearly note if some rounds are still pending evaluation.
7. Generate constructive, candidate-friendly feedback (personalized_feedback and suggested_topics) based ONLY on their own performance.
8. CANDIDATE FEEDBACK SECURITY: The candidate feedback must NOT reveal recruiter hiring notes, internal thresholds, confidential company guidelines, other candidates, ranking, internal recommendation, confidence score, internal rubric weights, or recruiter-only reasoning.
"""
    return _call_gemini_with_fallback(prompt, MultiSourceEvaluationResult)