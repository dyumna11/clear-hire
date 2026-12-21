export const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export function getAuthHeaders(): Record<string, string> {
  const token = localStorage.getItem('token');
  return token ? { 'Authorization': `Bearer ${token}` } : {};
}

async function handleResponse(response: Response) {
  if (!response.ok) {
    let errorDetail = 'API call failed';
    try {
      const data = await response.json();
      errorDetail = data.detail || errorDetail;
    } catch {
      // ignore
    }
    const err = new Error(errorDetail) as any;
    err.status = response.status;
    throw err;
  }
  return response.json();
}

export const api = {
  // Authentication
  async login(formValues: Record<string, string>) {
    const formData = new URLSearchParams();
    formData.append('username', formValues.email);
    formData.append('password', formValues.password);

    const res = await fetch(`${API_URL}/auth/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: formData.toString(),
    });
    const data = await handleResponse(res);
    if (data.access_token) {
      localStorage.setItem('token', data.access_token);
    }
    return data;
  },

  async register(formValues: Record<string, any>) {
    const res = await fetch(`${API_URL}/auth/register`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        company_name: formValues.company_name,
        company_industry: formValues.company_industry,
        name: formValues.name,
        email: formValues.email,
        password: formValues.password,
      }),
    });
    const data = await handleResponse(res);
    if (data.access_token) {
      localStorage.setItem('token', data.access_token);
    }
    return data;
  },

  async demoLogin() {
    const res = await fetch(`${API_URL}/auth/demo-login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
    });
    const data = await handleResponse(res);
    if (data.access_token) {
      localStorage.setItem('token', data.access_token);
    }
    return data;
  },

  async getMe() {
    const res = await fetch(`${API_URL}/auth/me`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async updateOnboarding(
    status: 'not_started' | 'in_progress' | 'completed' | 'skipped',
    step: number
  ) {
    const res = await fetch(`${API_URL}/auth/me/onboarding`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ status, step }),
    });
    return handleResponse(res);
  },

  // Campaigns
  async getCampaigns() {
    const res = await fetch(`${API_URL}/campaigns/`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async getCampaign(campaignId: number) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async createCampaign(payload: Record<string, any>) {
    const res = await fetch(`${API_URL}/campaigns/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({
        title: payload.title,
        department: payload.department,
        assessment_source: payload.assessment_source,
        job_description: payload.job_description || null,
        hiring_notes: payload.hiring_notes || null,
        evaluation_parameters: payload.evaluation_parameters || null,
      }),
    });
    return handleResponse(res);
  },

  async generateRubric(campaignId: number) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/generate-rubric`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async updateRubric(campaignId: number, rubric: Record<string, any>) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/rubric`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(rubric),
    });
    return handleResponse(res);
  },

  async approveRubric(campaignId: number) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/rubric/approve`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async importCampaignAssessments(campaignId: number, file: File) {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/import-assessments`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
      body: formData,
    });
    return handleResponse(res);
  },

  async getCampaignComparison(campaignId: number) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/comparison`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  // Candidates
  async getCandidates(campaignId: number) {
    const res = await fetch(`${API_URL}/candidates/campaign/${campaignId}`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async createCandidate(payload: Record<string, any>) {
    const res = await fetch(`${API_URL}/candidates/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({
        campaign_id: Number(payload.campaign_id),
        name: payload.name,
        email: payload.email,
        resume_url: payload.resume_url || null,
      }),
    });
    return handleResponse(res);
  },

  // Assessments
  async createAssessment(payload: Record<string, any>) {
    const res = await fetch(`${API_URL}/assessments/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({
        candidate_id: Number(payload.candidate_id),
        assessment_round: payload.assessment_round,
        assessment_source: payload.assessment_source,
        status: payload.status || 'Pending',
        coding_score: Number(payload.coding_score || 0),
        mcq_score: Number(payload.mcq_score || 0),
        problem_solving_score: Number(payload.problem_solving_score || 0),
        communication_score: Number(payload.communication_score || 0),
        duration_minutes: Number(payload.duration_minutes || 0),
      }),
    });
    return handleResponse(res);
  },

  async getAssessments() {
    const res = await fetch(`${API_URL}/assessments/`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  // Evaluations
  async generateEvaluation(arg: number | { assessment_id?: number; candidate_id?: number; interview_id?: number }) {
    const payload = typeof arg === 'number' ? { assessment_id: arg } : arg;
    const res = await fetch(`${API_URL}/evaluations/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async getEvaluation(evaluationId: number) {
    const res = await fetch(`${API_URL}/evaluations/${evaluationId}`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async getEvaluations() {
    const res = await fetch(`${API_URL}/evaluations/`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  // Interviews
  async getInterviews(candidateId: number) {
    const res = await fetch(`${API_URL}/interviews/candidate/${candidateId}`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async getInterviewsSummary(candidateId: number) {
    const res = await fetch(`${API_URL}/interviews/candidate/${candidateId}/summary`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async parseInterviewDocument(file: File) {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_URL}/interviews/parse-document`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
      body: formData,
    });
    return handleResponse(res);
  },

  async createInterview(payload: {
    candidate_id: number;
    transcript: string;
    interview_type: string;
    interview_date?: string | null;
  }) {
    const res = await fetch(`${API_URL}/interviews/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async updateInterview(
    interviewId: number,
    payload:
      | string
      | {
          transcript?: string;
          interview_type?: string;
          interview_date?: string | null;
        }
  ) {
    const body = typeof payload === 'string' ? { transcript: payload } : payload;
    const res = await fetch(`${API_URL}/interviews/${interviewId}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(body),
    });
    return handleResponse(res);
  },

  async analyzeInterview(interviewId: number) {
    const res = await fetch(`${API_URL}/interviews/${interviewId}/analyze`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async deleteInterview(interviewId: number) {
    const res = await fetch(`${API_URL}/interviews/${interviewId}`, {
      method: 'DELETE',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async generateInterviewFeedbackToken(interviewId: number) {
    const res = await fetch(`${API_URL}/interviews/${interviewId}/feedback-token`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  // Feedback Tokens
  async generateFeedbackToken(assessmentId: number) {
    const res = await fetch(`${API_URL}/assessments/${assessmentId}/feedback-token`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async getCandidateAssessmentLink(candidateId: number, forceRegenerate = false) {
    const url = `${API_URL}/candidates/${candidateId}/assessment-link${forceRegenerate ? '?force_regenerate=true' : ''}`;
    const res = await fetch(url, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  // Email Communications (Brevo SMTP, centrally managed)
  async getEmailTemplates() {
    const res = await fetch(`${API_URL}/emails/templates`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async previewCandidateEmail(payload: {
    candidate_id: number;
    template_type: string;
    subject?: string;
    body?: string;
  }) {
    const res = await fetch(`${API_URL}/emails/preview`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async sendCandidateEmail(payload: {
    candidate_id: number;
    template_type: string;
    subject: string;
    body: string;
    recruiter_approved: boolean;
  }) {
    const res = await fetch(`${API_URL}/emails/send`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async getCampaignEmailRecipients(campaignId: number) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/email-recipients`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async sendBulkCampaignEmails(
    campaignId: number,
    payload: {
      candidate_ids: number[];
      template_type: string;
      subject: string;
      body: string;
      recruiter_approved: boolean;
      skip_already_invited?: boolean;
    }
  ) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/emails/bulk`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async getEmailBatchStatus(batchId: string) {
    const res = await fetch(`${API_URL}/emails/batches/${encodeURIComponent(batchId)}`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async retryFailedEmailBatch(batchId: string) {
    const res = await fetch(`${API_URL}/emails/batches/${encodeURIComponent(batchId)}/retry-failed`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async retrySingleEmail(emailId: number) {
    const res = await fetch(`${API_URL}/emails/${emailId}/retry`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async getCampaignEmailHistory(campaignId: number) {
    const res = await fetch(`${API_URL}/campaigns/${campaignId}/emails`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async getCandidateEmailHistory(candidateId: number) {
    const res = await fetch(`${API_URL}/candidates/${candidateId}/emails`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  // Candidate Feedback View
  async getCandidateFeedback(assessmentIdOrToken: number | string, tokenOrUndefined?: string) {
    let url = `${API_URL}/candidate/feedback?token=${encodeURIComponent(String(assessmentIdOrToken))}`;
    if (typeof assessmentIdOrToken === 'number' && tokenOrUndefined) {
      url = `${API_URL}/candidate/assessments/${assessmentIdOrToken}/feedback?token=${encodeURIComponent(tokenOrUndefined)}`;
    }
    const res = await fetch(url, {
      method: 'GET',
    });
    return handleResponse(res);
  },

  // Integrations / External Assessments
  async importExternalAssessment(payload: Record<string, any>) {
    const res = await fetch(`${API_URL}/integrations/assessment`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async getExternalAssessment(assessmentId: number) {
    const res = await fetch(`${API_URL}/integrations/assessment/${assessmentId}`, {
      method: 'GET',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async generateExternalInterviewQuestions(assessmentId: number) {
    const res = await fetch(`${API_URL}/integrations/assessment/${assessmentId}/generate-questions`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },

  async generateExternalRecruiterReport(assessmentId: number) {
    const res = await fetch(`${API_URL}/integrations/assessment/${assessmentId}/generate-report`, {
      method: 'POST',
      headers: {
        ...getAuthHeaders(),
      },
    });
    return handleResponse(res);
  },
};
