import { useState, useEffect, useRef, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutDashboard,
  Users,
  ShieldCheck,
  Bell,
  Sparkles,
  Plus,
  ArrowRight,
  LogOut,
  FolderOpen,
  Clipboard,
  ExternalLink,
  Scale,
  ArrowLeft,
  CheckCircle,
  MessageSquare,
  FileText,
  AlertTriangle,
  Trash2,
  Layers,
  Check,
  Mic,
  HelpCircle,
  RotateCcw,
  UploadCloud,
  Download
} from 'lucide-react'
import CreateCampaignModal from './CreateCampaignModal'
import ThemeToggle from './ThemeToggle'
import ProductTour, { type TourStep } from './ProductTour'
import CampaignComparisonSection, { type CampaignComparisonData } from './CampaignComparisonSection'
import SecurityPrivacyView from './SecurityPrivacyView'
import { api } from '../utils/api'

interface RecruiterDashboardProps {
  darkMode: boolean
  toggleDarkMode: () => void
  onGoToHome: () => void
  demoTriggered?: boolean
  clearDemoTriggered?: () => void
}

export default function RecruiterDashboard({
  darkMode,
  toggleDarkMode,
  onGoToHome,
  demoTriggered,
  clearDemoTriggered
}: RecruiterDashboardProps) {
  const [isEmptyState, setIsEmptyState] = useState(false)
  const [isModalOpen, setIsModalOpen] = useState(false)

  // Subview routing
  const [subView, setSubView] = useState<'overview' | 'campaigns' | 'candidates' | 'campaign-detail' | 'candidate-detail' | 'security'>('overview')

  // Auth States
  const [token, setToken] = useState<string | null>(localStorage.getItem('token'))
  const [authView, setAuthView] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [companyName, setCompanyName] = useState('')
  const [companyIndustry, setCompanyIndustry] = useState('')
  const [recruiterInfo, setRecruiterInfo] = useState<any>(null)
  const [authError, setAuthError] = useState<string | null>(null)
  const [authLoading, setAuthLoading] = useState(false)

  // API Data States
  const [campaigns, setCampaigns] = useState<any[]>([])
  const [campaignsLoading, setCampaignsLoading] = useState(false)
  const [selectedCampaignId, setSelectedCampaignId] = useState<number | null>(null)
  const [selectedCampaignDetail, setSelectedCampaignDetail] = useState<any>(null)
  const [candidatesList, setCandidatesList] = useState<any[]>([])
  const [selectedCandidateId, setSelectedCandidateId] = useState<number | null>(null)
  const [selectedCandidateDetail, setSelectedCandidateDetail] = useState<any>(null)
  const [candidateAssessments, setCandidateAssessments] = useState<any[]>([])
  const [candidateEvaluation, setCandidateEvaluation] = useState<any>(null)
  const [selectedExternalAssessment, setSelectedExternalAssessment] = useState<any>(null)
  const [importSourceTab, setImportSourceTab] = useState<'manual' | 'import' | 'interview'>('manual')
  const [externalJsonText, setExternalJsonText] = useState('')
  const [importingExternal, setImportingExternal] = useState(false)
  const [generatingQuestions, setGeneratingQuestions] = useState(false)
  const [generatingReport, setGeneratingReport] = useState(false)

  // Rubric Edit States
  const [isEditingRubric, setIsEditingRubric] = useState(false)
  const [editWeightsTech, setEditWeightsTech] = useState(40)
  const [editWeightsProblem, setEditWeightsProblem] = useState(30)
  const [editWeightsComm, setEditWeightsComm] = useState(15)
  const [editWeightsProj, setEditWeightsProj] = useState(15)
  const [editMinCoding, setEditMinCoding] = useState(70)
  const [editMinOverall, setEditMinOverall] = useState(70)
  const [editMandatorySkills, setEditMandatorySkills] = useState('')
  const [editPreferredSkills, setEditPreferredSkills] = useState('')
  const [editGuidelines, setEditGuidelines] = useState('')

  // Bulk Assessment Import & Comparison States
  const [importFile, setImportFile] = useState<File | null>(null)
  const [importingBulk, setImportingBulk] = useState(false)
  const [importDragging, setImportDragging] = useState(false)
  const [importSummary, setImportSummary] = useState<{
    imported_candidates: number
    created_assessments: number
    updated_assessments: number
    skipped_rows: number
    errors: string[]
  } | null>(null)
  const [importError, setImportError] = useState<string | null>(null)
  const [campaignComparison, setCampaignComparison] = useState<CampaignComparisonData | null>(null)
  const [comparisonLoading, setComparisonLoading] = useState(false)
  const importFileInputRef = useRef<HTMLInputElement | null>(null)

  // Add Assessment States
  const [newRound, setNewRound] = useState('Technical Round 1')
  const [newScoreCoding, setNewScoreCoding] = useState(80)
  const [newScoreMcq, setNewScoreMcq] = useState(80)
  const [newScoreProblem, setNewScoreProblem] = useState(80)
  const [newScoreComm, setNewScoreComm] = useState(80)
  const [savingAssessment, setSavingAssessment] = useState(false)

  // Share Token States
  const [shareTokenText, setShareTokenText] = useState('')
  const [generatingShareToken, setGeneratingShareToken] = useState(false)
  const [evaluationLoading, setEvaluationLoading] = useState(false)
  const [evaluationError, setEvaluationError] = useState<string | null>(null)

  // Interview States
  const [candidateInterviews, setCandidateInterviews] = useState<any[]>([])
  const [interviewTranscript, setInterviewTranscript] = useState('')
  const [savingInterview, setSavingInterview] = useState(false)
  const [analyzingInterview, setAnalyzingInterview] = useState(false)
  const [interviewError, setInterviewError] = useState<string | null>(null)

  // Notifications dropdown simulation
  const [showNotifications, setShowNotifications] = useState(false)
  const [showProfileMenu, setShowProfileMenu] = useState(false)
  const [showHelpMenu, setShowHelpMenu] = useState(false)

  // Progressive Onboarding Walkthrough States
  const [activeTourStepIndex, setActiveTourStepIndex] = useState<number | null>(null)
  const [onboardingReady, setOnboardingReady] = useState(false)
  const [onboardingStatus, setOnboardingStatus] = useState<'not_started' | 'in_progress' | 'completed' | 'skipped'>('not_started')
  const [onboardingStep, setOnboardingStep] = useState(0)
  const [campaignsLoadedOnce, setCampaignsLoadedOnce] = useState(false)
  const onboardingInitializedRef = useRef(false)
  const dismissedThisVisitRef = useRef(false)
  const prevSubViewRef = useRef<typeof subView>('overview')
  const stepTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const notifications = [
    { text: 'Alex Rivera viewed transparency report', time: '10 min ago' },
    { text: 'Sarah Jenkins accepted offer letter', time: '4 hours ago' },
    { text: 'Campaign Software Engineer Backend synchronized', time: '5 hours ago' },
  ]

  // Main menu links
  const menuItems = [
    { name: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" />, view: 'overview' as const },
    { name: 'Campaigns', icon: <FolderOpen className="w-4 h-4" />, view: 'campaigns' as const },
    { name: 'Candidates', icon: <Users className="w-4 h-4" />, view: 'candidates' as const },
    { name: 'Security & Privacy', icon: <ShieldCheck className="w-4 h-4" />, view: 'security' as const },
  ]

  // Recruiter info sync on startup
  useEffect(() => {
    if (token) {
      api.getMe()
        .then((me) => {
          setRecruiterInfo(me)
          loadCampaigns()
        })
        .catch(() => {
          handleLogout()
        })
    }
  }, [token])

  // Clean up any pending onboarding timer on unmount
  useEffect(() => {
    return () => {
      if (stepTimerRef.current) {
        clearTimeout(stepTimerRef.current)
        stepTimerRef.current = null
      }
    }
  }, [])

  // Initialize per-user onboarding progress from backend (authoritative across devices) + localStorage fallback
  useEffect(() => {
    if (!token || !recruiterInfo || !campaignsLoadedOnce || onboardingInitializedRef.current) {
      return
    }
    onboardingInitializedRef.current = true

    const storageKey = `clearhire_onboarding_${recruiterInfo.id}`
    const serverStatus = recruiterInfo.onboarding_status as 'not_started' | 'in_progress' | 'completed' | 'skipped' | undefined
    const serverStep = typeof recruiterInfo.onboarding_step === 'number' ? recruiterInfo.onboarding_step : 0

    let localState: { status?: string; step?: number } | null = null
    try {
      const raw = localStorage.getItem(storageKey)
      if (raw) localState = JSON.parse(raw)
    } catch {
      localState = null
    }

    const effectiveStatus = (
      serverStatus && serverStatus !== 'not_started'
        ? serverStatus
        : localState?.status || serverStatus || 'not_started'
    ) as 'not_started' | 'in_progress' | 'completed' | 'skipped'

    const effectiveStep =
      serverStatus === 'in_progress' || serverStatus === 'completed'
        ? serverStep
        : typeof localState?.step === 'number'
        ? localState.step
        : 0

    setOnboardingStatus(effectiveStatus)
    setOnboardingStep(Math.max(0, Math.min(effectiveStep, 6)))
    setOnboardingReady(true)
  }, [token, recruiterInfo, campaignsLoadedOnce])

  // Progressive 6-step onboarding trigger: shows only the step matching the user's current stage
  // as they advance through ClearHire.
  useEffect(() => {
    if (prevSubViewRef.current !== subView) {
      prevSubViewRef.current = subView
      dismissedThisVisitRef.current = false
    }

    if (!onboardingReady || campaignsLoading || isModalOpen || activeTourStepIndex !== null) {
      return
    }
    if (onboardingStatus === 'completed' || onboardingStatus === 'skipped') {
      return
    }
    if (dismissedThisVisitRef.current) {
      return
    }

    let nextStep: number | null = null
    if (subView === 'overview' || subView === 'campaigns') {
      if (subView === 'overview' && onboardingStep <= 0) {
        nextStep = 0
      } else if (onboardingStep <= 1) {
        nextStep = 1
      }
    } else if (subView === 'campaign-detail' && selectedCampaignDetail) {
      if (onboardingStep <= 2) {
        nextStep = 2
      } else if (onboardingStep === 3 && candidatesList.length > 0) {
        nextStep = 3
      }
    } else if (subView === 'candidate-detail' && selectedCandidateDetail) {
      if (onboardingStep <= 4) {
        nextStep = 4
      } else if (onboardingStep === 5 && shareTokenText) {
        nextStep = 5
      }
    }

    if (nextStep === null) return

    if (stepTimerRef.current) clearTimeout(stepTimerRef.current)
    stepTimerRef.current = setTimeout(() => {
      setActiveTourStepIndex(nextStep)
    }, 300)

    return () => {
      if (stepTimerRef.current) {
        clearTimeout(stepTimerRef.current)
        stepTimerRef.current = null
      }
    }
  }, [
    onboardingReady,
    onboardingStatus,
    onboardingStep,
    subView,
    campaignsLoading,
    isModalOpen,
    activeTourStepIndex,
    selectedCampaignDetail,
    selectedCandidateDetail,
    candidatesList.length,
    shareTokenText,
  ])

  useEffect(() => {
    if (demoTriggered) {
      handleTryDemo()
      if (clearDemoTriggered) {
        clearDemoTriggered()
      }
    }
  }, [demoTriggered])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setAuthLoading(true)
    setAuthError(null)
    try {
      await api.login({ email, password })
      const me = await api.getMe()
      setRecruiterInfo(me)
      setToken(localStorage.getItem('token'))
      setSubView('overview')
    } catch (err: any) {
      setAuthError(err.message || 'Login failed')
    } finally {
      setAuthLoading(false)
    }
  }

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault()
    setAuthLoading(true)
    setAuthError(null)
    try {
      await api.register({ company_name: companyName, company_industry: companyIndustry, name, email, password })
      const me = await api.getMe()
      setRecruiterInfo(me)
      setToken(localStorage.getItem('token'))
      setSubView('overview')
    } catch (err: any) {
      setAuthError(err.message || 'Registration failed')
    } finally {
      setAuthLoading(false)
    }
  }

  const handleTryDemo = async () => {
    setAuthLoading(true)
    setAuthError(null)
    try {
      await api.demoLogin()
      const me = await api.getMe()
      setRecruiterInfo(me)
      setToken(localStorage.getItem('token'))
      setSubView('overview')
    } catch (err: any) {
      localStorage.removeItem('token')
      setAuthError(err.message || 'Demo login failed. Please try again.')
    } finally {
      setAuthLoading(false)
    }
  }

  const handleLogout = () => {
    if (stepTimerRef.current) {
      clearTimeout(stepTimerRef.current)
      stepTimerRef.current = null
    }
    localStorage.removeItem('token')
    onboardingInitializedRef.current = false
    dismissedThisVisitRef.current = false
    setOnboardingReady(false)
    setOnboardingStatus('not_started')
    setOnboardingStep(0)
    setCampaignsLoadedOnce(false)
    setActiveTourStepIndex(null)
    setShowHelpMenu(false)
    setToken(null)
    setRecruiterInfo(null)
    onGoToHome()
  }

  const persistOnboarding = (
    status: 'not_started' | 'in_progress' | 'completed' | 'skipped',
    step: number
  ) => {
    setOnboardingStatus(status)
    setOnboardingStep(step)
    const recruiterId = recruiterInfo?.id
    if (recruiterId) {
      try {
        localStorage.setItem(
          `clearhire_onboarding_${recruiterId}`,
          JSON.stringify({ status, step })
        )
      } catch {
        // ignore storage quota errors
      }
      setRecruiterInfo((prev: any) =>
        prev ? { ...prev, onboarding_status: status, onboarding_step: step } : prev
      )
    }
    api.updateOnboarding(status, step).catch((err) => {
      console.warn('Could not sync onboarding progress to server:', err)
    })
  }

  const handleRestartTour = () => {
    setShowHelpMenu(false)
    setIsModalOpen(false)
    dismissedThisVisitRef.current = false
    setSubView('overview')
    persistOnboarding('not_started', 0)
    setActiveTourStepIndex(0)
  }

  const handleOpenTourStep = async (stepIndex: number) => {
    setShowHelpMenu(false)
    setIsModalOpen(false)
    dismissedThisVisitRef.current = false

    if (stepIndex === 0 || stepIndex === 1) {
      setSubView('overview')
      setActiveTourStepIndex(stepIndex)
      return
    }
    if (stepIndex === 2 || stepIndex === 3) {
      await ensureCampaignForTour()
      setActiveTourStepIndex(stepIndex)
      return
    }
    if (stepIndex === 4 || stepIndex === 5) {
      await ensureCandidateForTour()
      setActiveTourStepIndex(stepIndex)
    }
  }

  const handleTourAcknowledge = (stepIndex: number) => {
    setActiveTourStepIndex(null)
    const nextProgress = Math.max(onboardingStep, stepIndex + 1)

    if (stepIndex >= 5) {
      dismissedThisVisitRef.current = true
      persistOnboarding('completed', 6)
      return
    }

    persistOnboarding('in_progress', nextProgress)

    // Pair action-guiding steps cleanly on the same page:
    // Step 1 (Dashboard) -> Step 2 (Manage button)
    // Step 3 (Add Candidate) -> Step 4 (Open Detail button)
    if (stepIndex === 0 && (subView === 'overview' || subView === 'campaigns')) {
      dismissedThisVisitRef.current = false
      setTimeout(() => setActiveTourStepIndex(1), 220)
      return
    }
    if (stepIndex === 2 && subView === 'campaign-detail' && candidatesList.length > 0) {
      dismissedThisVisitRef.current = false
      setTimeout(() => setActiveTourStepIndex(3), 220)
      return
    }

    dismissedThisVisitRef.current = true
  }

  const handleTourSkip = (stepIndex: number) => {
    setActiveTourStepIndex(null)
    dismissedThisVisitRef.current = true
    persistOnboarding('skipped', Math.max(onboardingStep, stepIndex))
  }

  const loadCampaigns = async () => {
    setCampaignsLoading(true)
    try {
      const data = await api.getCampaigns()
      setCampaigns(data)
      setIsEmptyState(data.length === 0)
      setCampaignsLoadedOnce(true)
      return data as any[]
    } catch (err) {
      console.error(err)
      setCampaignsLoadedOnce(true)
      return [] as any[]
    } finally {
      setCampaignsLoading(false)
    }
  }

  const handleCreateCampaign = async (newCamp: any) => {
    try {
      await api.createCampaign(newCamp)
      await loadCampaigns()
      setIsModalOpen(false)
    } catch (err: any) {
      alert(err.message || 'Failed to create campaign')
    }
  }

  const viewCampaignDetail = async (campaignId: number) => {
    try {
      const detail = await api.getCampaign(campaignId)
      setSelectedCampaignDetail(detail)
      setSelectedCampaignId(campaignId)
      const candidates = await loadCampaignCandidates(campaignId)
      setImportSummary(null)
      setImportError(null)
      setImportFile(null)
      await loadCampaignComparison(campaignId)
      
      // Initialize rubric edit state
      if (detail.evaluation_rubric) {
        const rubric = detail.evaluation_rubric
        setEditWeightsTech(rubric.weights?.technical || 40)
        setEditWeightsProblem(rubric.weights?.problem_solving || 30)
        setEditWeightsComm(rubric.weights?.communication || 15)
        setEditWeightsProj(rubric.weights?.projects || 15)
        setEditMinCoding(rubric.minimum_scores?.coding || 70)
        setEditMinOverall(rubric.minimum_scores?.overall || 70)
        setEditMandatorySkills(rubric.mandatory_skills?.join(', ') || '')
        setEditPreferredSkills(rubric.preferred_skills?.join(', ') || '')
        setEditGuidelines(rubric.evaluation_guidelines || '')
      }
      
      setSubView('campaign-detail')
      return { detail, candidates }
    } catch (err) {
      console.error(err)
      return null
    }
  }

  const loadCampaignCandidates = async (campaignId: number) => {
    try {
      const candidates = await api.getCandidates(campaignId)
      setCandidatesList(candidates)
      return candidates as any[]
    } catch (err) {
      console.error(err)
      return [] as any[]
    }
  }

  const loadCampaignComparison = async (campaignId: number) => {
    setComparisonLoading(true)
    try {
      const data = await api.getCampaignComparison(campaignId)
      setCampaignComparison(data)
      return data as CampaignComparisonData
    } catch (err) {
      console.error('Failed to load campaign comparison:', err)
      return null
    } finally {
      setComparisonLoading(false)
    }
  }

  const SAMPLE_ASSESSMENT_CSV = [
    'name,email,coding_score,mcq_score,problem_solving_score,communication_score,overall_score,assessment_round,resume_url',
    'Elena Rostova,elena.rostova@example.com,89,84,91,86,88,Online Assessment,https://example.com/resumes/elena.pdf',
    'Devon Brooks,devon.brooks@example.com,76,82,78,84,80,Online Assessment,',
    'Kiran Patel,kiran.patel@example.com,92,90,94,81,89,Online Assessment,https://example.com/resumes/kiran.pdf',
  ].join('\n')

  const handleDownloadSampleCsv = () => {
    const blob = new Blob([SAMPLE_ASSESSMENT_CSV], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'clearhire_sample_assessments.csv'
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }

  const handleLoadSampleCsv = () => {
    const sampleFile = new File([SAMPLE_ASSESSMENT_CSV], 'clearhire_sample_assessments.csv', {
      type: 'text/csv',
    })
    setImportFile(sampleFile)
    setImportError(null)
    setImportSummary(null)
  }

  const handleBulkImport = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedCampaignId || !importFile) return
    setImportingBulk(true)
    setImportError(null)
    setImportSummary(null)
    try {
      const result = await api.importCampaignAssessments(selectedCampaignId, importFile)
      setImportSummary(result)
      setImportFile(null)
      if (importFileInputRef.current) importFileInputRef.current.value = ''
      await Promise.all([
        loadCampaignCandidates(selectedCampaignId),
        loadCampaignComparison(selectedCampaignId),
      ])
    } catch (err: any) {
      setImportError(err.message || 'Bulk import failed. Please check your file format.')
    } finally {
      setImportingBulk(false)
    }
  }

  const generateRubric = async () => {
    if (!selectedCampaignId) return
    try {
      const updatedCampaign = await api.generateRubric(selectedCampaignId)
      setSelectedCampaignDetail(updatedCampaign)
      // Refresh fields
      const rubric = updatedCampaign.evaluation_rubric
      setEditWeightsTech(rubric.weights?.technical || 40)
      setEditWeightsProblem(rubric.weights?.problem_solving || 30)
      setEditWeightsComm(rubric.weights?.communication || 15)
      setEditWeightsProj(rubric.weights?.projects || 15)
      setEditMinCoding(rubric.minimum_scores?.coding || 70)
      setEditMinOverall(rubric.minimum_scores?.overall || 70)
      setEditMandatorySkills(rubric.mandatory_skills?.join(', ') || '')
      setEditPreferredSkills(rubric.preferred_skills?.join(', ') || '')
      setEditGuidelines(rubric.evaluation_guidelines || '')
    } catch (err: any) {
      alert(err.message || 'Failed to generate rubric')
    }
  }

  const saveRubricEdits = async () => {
    if (!selectedCampaignId) return
    try {
      const rubricPayload = {
        weights: {
          technical: Number(editWeightsTech),
          problem_solving: Number(editWeightsProblem),
          communication: Number(editWeightsComm),
          projects: Number(editWeightsProj),
        },
        minimum_scores: {
          coding: Number(editMinCoding),
          overall: Number(editMinOverall),
        },
        mandatory_skills: editMandatorySkills.split(',').map(s => s.trim()).filter(Boolean),
        preferred_skills: editPreferredSkills.split(',').map(s => s.trim()).filter(Boolean),
        evaluation_guidelines: editGuidelines,
      }
      const updatedCampaign = await api.updateRubric(selectedCampaignId, rubricPayload)
      setSelectedCampaignDetail(updatedCampaign)
      setIsEditingRubric(false)
    } catch (err: any) {
      alert(err.message || 'Failed to update rubric')
    }
  }

  const approveRubric = async () => {
    if (!selectedCampaignId) return
    try {
      const approvedCampaign = await api.approveRubric(selectedCampaignId)
      setSelectedCampaignDetail(approvedCampaign)
      setIsEditingRubric(false)
      loadCampaigns() // refresh overall list
    } catch (err: any) {
      alert(err.message || 'Failed to approve rubric')
    }
  }

  const viewCandidateDetail = async (
    candidateId: number,
    candidateOverride?: any,
    campaignDetailOverride?: any
  ) => {
    try {
      // Find candidate in override or candidatesList
      const candidateObj = candidateOverride || candidatesList.find(c => c.id === candidateId)
      setSelectedCandidateDetail(candidateObj)
      setSelectedCandidateId(candidateId)
      if (campaignDetailOverride) {
        setSelectedCampaignDetail(campaignDetailOverride)
        setSelectedCampaignId(campaignDetailOverride.id)
      }
      setShareTokenText('')
      setInterviewError(null)
      
      // Load candidate's assessments
      const allAssessments = await api.getAssessments()
      const filtered = allAssessments.filter((a: any) => a.candidate_id === candidateId)
      setCandidateAssessments(filtered)

      // Load candidate's interviews
      try {
        const interviews = await api.getInterviews(candidateId)
        setCandidateInterviews(interviews)
        if (interviews.length > 0) {
          setInterviewTranscript(interviews[0].transcript)
        } else {
          setInterviewTranscript('')
        }
      } catch (err) {
        console.error('Failed to load candidate interviews:', err)
        setCandidateInterviews([])
        setInterviewTranscript('')
      }

      // Reset evaluation and external info
      setCandidateEvaluation(null)
      setSelectedExternalAssessment(null)

      try {
        const evals = await api.getEvaluations()
        const matchedEval = evals.find((ev: any) => 
          ev.candidate_id === candidateId || 
          (filtered.length > 0 && ev.assessment_id === filtered[0].id)
        )
        if (matchedEval) {
          setCandidateEvaluation(matchedEval)
        }
      } catch {
        // Evaluation not generated yet
      }

      if (filtered.length > 0 && filtered[0].assessment_source === 'External') {
        try {
          const extData = await api.getExternalAssessment(filtered[0].id)
          setSelectedExternalAssessment(extData)
        } catch (err) {
          console.error('Failed to load external assessment details:', err)
        }
      }

      setSubView('candidate-detail')
    } catch (err) {
      console.error(err)
    }
  }

  const handleSaveAssessment = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedCandidateId) return
    setSavingAssessment(true)
    try {
      await api.createAssessment({
        candidate_id: selectedCandidateId,
        assessment_round: newRound,
        assessment_source: selectedCampaignDetail?.assessment_source || 'Offline',
        coding_score: newScoreCoding,
        mcq_score: newScoreMcq,
        problem_solving_score: newScoreProblem,
        communication_score: newScoreComm,
      })
      // Reload details
      await viewCandidateDetail(selectedCandidateId)
    } catch (err: any) {
      alert(err.message || 'Failed to save assessment')
    } finally {
      setSavingAssessment(false)
    }
  }

  const handleGenerateEvaluation = async (assessmentId?: number) => {
    setEvaluationLoading(true)
    setEvaluationError(null)
    try {
      let evalObj
      if (selectedCandidateId) {
        evalObj = await api.generateEvaluation({
          candidate_id: selectedCandidateId,
          assessment_id: assessmentId || (candidateAssessments[0]?.id),
          interview_id: candidateInterviews[0]?.id
        })
      } else if (assessmentId) {
        evalObj = await api.generateEvaluation(assessmentId)
      }
      setCandidateEvaluation(evalObj)
      if (selectedCandidateId) {
        const refreshed = await api.getInterviews(selectedCandidateId)
        setCandidateInterviews(refreshed)
      }
    } catch (err: any) {
      setEvaluationError(err.message || 'Evaluation generation failed')
    } finally {
      setEvaluationLoading(false)
    }
  }

  const handleSaveInterview = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    if (!selectedCandidateId) return
    const cleaned = interviewTranscript.trim()
    if (cleaned.length < 10) {
      setInterviewError("Interview transcript must be at least 10 characters long.")
      return
    }
    setSavingInterview(true)
    setInterviewError(null)
    try {
      if (candidateInterviews.length > 0) {
        await api.updateInterview(candidateInterviews[0].id, cleaned)
      } else {
        await api.createInterview({
          candidate_id: selectedCandidateId,
          transcript: cleaned
        })
      }
      const refreshed = await api.getInterviews(selectedCandidateId)
      setCandidateInterviews(refreshed)
    } catch (err: any) {
      setInterviewError(err.message || 'Failed to save interview')
    } finally {
      setSavingInterview(false)
    }
  }

  const handleAnalyzeInterview = async (interviewId?: number) => {
    if (!selectedCandidateId) return
    setAnalyzingInterview(true)
    setInterviewError(null)
    try {
      let targetId = interviewId || candidateInterviews[0]?.id
      const cleaned = interviewTranscript.trim()
      if (!targetId) {
        if (cleaned.length < 10) {
          setInterviewError("Please enter a valid transcript before analyzing.")
          setAnalyzingInterview(false)
          return
        }
        const created = await api.createInterview({
          candidate_id: selectedCandidateId,
          transcript: cleaned
        })
        targetId = created.id
      } else if (candidateInterviews[0]?.transcript !== cleaned) {
        await api.updateInterview(targetId, cleaned)
      }

      await api.analyzeInterview(targetId)
      const refreshed = await api.getInterviews(selectedCandidateId)
      setCandidateInterviews(refreshed)
    } catch (err: any) {
      setInterviewError(err.message || 'Failed to analyze interview')
    } finally {
      setAnalyzingInterview(false)
    }
  }

  const handleDeleteInterview = async (interviewId: number) => {
    if (!confirm('Are you sure you want to delete this interview record?')) return
    try {
      await api.deleteInterview(interviewId)
      if (selectedCandidateId) {
        const refreshed = await api.getInterviews(selectedCandidateId)
        setCandidateInterviews(refreshed)
      }
      setInterviewTranscript('')
    } catch (err: any) {
      alert(err.message || 'Failed to delete interview')
    }
  }

  const handlePopulateSampleInterview = () => {
    const sample = `Interviewer: Hi Alex, thanks for joining today. Could you tell me about a challenging project you recently worked on?

Candidate: In my previous role as a backend engineer, we built a distributed task queue handling millions of events daily. Our PostgreSQL database started experiencing high CPU usage and query latency spikes above 2 seconds during peak loads.

Interviewer: That sounds critical. How did you diagnose and approach the bottleneck?

Candidate: I ran EXPLAIN ANALYZE on the slow queries and discovered a sequential table scan on a partitioned table with over 15 million rows because an index on the status and created_at columns was missing. I added a composite B-tree index concurrently to avoid downtime, and introduced Redis for caching the idempotency checks. This dropped p99 query latency from 2,100ms down to 42ms.

Interviewer: Great decomposition. Can you explain how you handled cache invalidation and potential race conditions?

Candidate: We adopted a write-through pattern combined with short TTLs and distributed locks using Redis Redlock for concurrent workers writing to the same job state. If a cache miss occurred, we read from a PostgreSQL read-replica.

Interviewer: Excellent. If you had to design this system for 10x the traffic next year, what trade-offs would you consider?

Candidate: At 10x volume, relational databases wouldn't scale cost-effectively for the raw event queue. I would separate the state store from the messaging backbone by adopting Apache Kafka for high-throughput event streaming, while keeping PostgreSQL for transactional account records.`;
    setInterviewTranscript(sample);
  }

  const handleLoadSampleJson = () => {
    const sample = {
      "candidate_name": selectedCandidateDetail?.name || "Alex Sharma",
      "assessment_name": "Software Engineer Assessment",
      "overall_score": 82,
      "questions": [
        {
          "question": "Graph Traversal",
          "skill": "Algorithms",
          "score": 70,
          "time_taken": 420,
          "tests_passed": 8,
          "tests_total": 10
        },
        {
          "question": "SQL Query",
          "skill": "SQL",
          "score": 95,
          "time_taken": 180,
          "tests_passed": 10,
          "tests_total": 10
        }
      ]
    }
    setExternalJsonText(JSON.stringify(sample, null, 2))
  }

  const handleImportExternalAssessment = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedCandidateId) return
    setImportingExternal(true)
    try {
      let parsed = JSON.parse(externalJsonText)
      parsed.candidate_id = selectedCandidateId
      
      const newAssessment = await api.importExternalAssessment(parsed)
      await viewCandidateDetail(selectedCandidateId)
      
      const extData = await api.getExternalAssessment(newAssessment.id)
      setSelectedExternalAssessment(extData)
      
      alert("External assessment imported successfully!")
    } catch (err: any) {
      alert("Import failed: " + (err.message || "Invalid JSON syntax"))
    } finally {
      setImportingExternal(false)
    }
  }

  const handleGenerateQuestions = async (assessmentId: number) => {
    setGeneratingQuestions(true)
    try {
      const data = await api.generateExternalInterviewQuestions(assessmentId)
      setSelectedExternalAssessment((prev: any) => ({
        ...prev,
        interview_questions: data.interview_questions
      }))
    } catch (err: any) {
      alert(err.message || 'Failed to generate interview questions')
    } finally {
      setGeneratingQuestions(false)
    }
  }

  const handleGenerateReport = async (assessmentId: number) => {
    setGeneratingReport(true)
    try {
      const data = await api.generateExternalRecruiterReport(assessmentId)
      setSelectedExternalAssessment((prev: any) => ({
        ...prev,
        evaluation_report: data.evaluation_report
      }))
    } catch (err: any) {
      alert(err.message || 'Failed to generate evaluation report')
    } finally {
      setGeneratingReport(false)
    }
  }

  const handleGenerateShareToken = async (assessmentId?: number) => {
    setGeneratingShareToken(true)
    try {
      let data
      let tokenLink
      if (assessmentId) {
        data = await api.generateFeedbackToken(assessmentId)
        tokenLink = `${window.location.origin}/candidate/assessments/${assessmentId}/feedback?token=${data.token}`
        localStorage.setItem('candidate_assessment_id', String(assessmentId))
      } else if (candidateAssessments.length > 0) {
        data = await api.generateFeedbackToken(candidateAssessments[0].id)
        tokenLink = `${window.location.origin}/candidate/assessments/${candidateAssessments[0].id}/feedback?token=${data.token}`
        localStorage.setItem('candidate_assessment_id', String(candidateAssessments[0].id))
      } else if (candidateInterviews.length > 0) {
        data = await api.generateInterviewFeedbackToken(candidateInterviews[0].id)
        tokenLink = `${window.location.origin}/candidate/feedback?token=${data.token}`
      } else {
        alert('No assessment or interview available to share')
        return
      }
      setShareTokenText(tokenLink)
      localStorage.setItem('candidate_feedback_token', data.token)
      // Trigger Step 6 right after the share link is generated
      if (
        onboardingStatus !== 'completed' &&
        onboardingStatus !== 'skipped' &&
        onboardingStep <= 5
      ) {
        dismissedThisVisitRef.current = false
        setTimeout(() => setActiveTourStepIndex(5), 300)
      }
    } catch (err: any) {
      alert(err.message || 'Failed to generate token')
    } finally {
      setGeneratingShareToken(false)
    }
  }

  const ensureCampaignForTour = async () => {
    const list = campaigns.length > 0 ? campaigns : await loadCampaigns()
    if (!list || list.length === 0) {
      setSubView('campaigns')
      return null
    }
    const targetCampaignId =
      selectedCampaignId && list.some((c: any) => c.id === selectedCampaignId)
        ? selectedCampaignId
        : list[0].id
    return viewCampaignDetail(targetCampaignId)
  }

  const ensureCandidateForTour = async () => {
    const campaignResult = await ensureCampaignForTour()
    if (!campaignResult || campaignResult.candidates.length === 0) return null
    const targetCandidate =
      selectedCandidateId && campaignResult.candidates.some((c: any) => c.id === selectedCandidateId)
        ? campaignResult.candidates.find((c: any) => c.id === selectedCandidateId)
        : campaignResult.candidates[0]
    await viewCandidateDetail(targetCandidate.id, targetCandidate, campaignResult.detail)
    return targetCandidate
  }

  const tourSteps = useMemo<TourStep[]>(
    () => [
      {
        id: 'dashboard-overview',
        title: 'Your Recruiter Dashboard',
        description:
          'Welcome to ClearHire! Track your hiring campaigns, monitor funnel progression, and create new roles from here.',
        selector: '[data-tour="dashboard-overview"]',
        nextHint: 'Next: Click Manage on a campaign to inspect its rubric and candidates.',
        placement: 'bottom',
      },
      {
        id: 'manage-campaign',
        title: 'Click Manage to Open a Campaign',
        description:
          'Click Manage on any campaign row to open its workspace, review or approve the AI evaluation rubric, and manage applicants.',
        selector: '[data-tour="manage-campaign-btn"]',
        fallbackSelectors: ['[data-tour="create-campaign-btn"]', '[data-tour="dashboard-overview"]'],
        nextHint: 'Click Manage on a campaign to continue to Step 3.',
        placement: 'left',
      },
      {
        id: 'import-assessments',
        title: 'Import Assessment Scores',
        description:
          'Bulk import candidates and assessment scores from CSV, Excel (.xlsx), or JSON instead of adding candidates one by one. Re-importing the same file updates scores cleanly without duplicates.',
        selector: '[data-tour="add-candidate-panel"]',
        fallbackSelectors: ['[data-tour="candidates-list-panel"]', '[data-tour="create-campaign-btn"]'],
        nextHint: 'Next: Compare all candidates below and click Open Detail on any row.',
        placement: 'bottom',
      },
      {
        id: 'open-candidate-detail',
        title: 'Click Open Detail on a Candidate',
        description:
          'Click Open Detail to view this candidate’s assessment marks, interview transcript, AI rubric evaluation, and shareable feedback options.',
        selector: '[data-tour="open-candidate-detail-btn"]',
        fallbackSelectors: ['[data-tour="candidates-list-panel"]'],
        nextHint: 'Click Open Detail to continue to Step 5.',
        placement: 'left',
      },
      {
        id: 'view-evaluation-result',
        title: 'Evaluation Result Generated Below',
        description:
          'The candidate’s evaluation result has been generated below — scroll down to review the AI recommendation, rubric match %, strengths, weaknesses, and reasoning. Click "Get Secure Share Link" when you’re ready to share feedback.',
        selector: '[data-tour="share-feedback-btn"]',
        fallbackSelectors: [
          '[data-tour="evaluation-panel"]',
          '[data-tour="evidence-sources-bar"]',
          '[data-tour="assessment-marks-panel"]',
        ],
        nextHint: 'Click "Get Secure Share Link" to unlock the final step.',
        placement: 'top',
      },
      {
        id: 'share-feedback-link',
        title: 'Share & Open Feedback Link',
        description:
          'Your secure feedback link is ready! This link can be sent to the candidate and opened by copy-pasting the same URL into a browser. It expires automatically in 7 days and keeps your private recruiter notes hidden.',
        selector: '[data-tour="share-link-box"]',
        fallbackSelectors: ['[data-tour="share-feedback-btn"]', '[data-tour="help-menu-btn"]'],
        nextHint: 'You can replay any tip anytime from the Help button.',
        placement: 'top',
      },
    ],
    []
  )

  // Auth Screen Render
  if (!token) {
    return (
      <div className="min-h-screen w-full bg-zinc-50 dark:bg-zinc-950 text-zinc-900 dark:text-zinc-50 flex items-center justify-center p-6">
        <div className="max-w-md w-full rounded-3xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950/40 backdrop-blur-xl p-8 shadow-premium space-y-6 text-left">
          {/* Logo */}
          <div className="flex items-center gap-2.5 cursor-pointer justify-center" onClick={onGoToHome}>
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
              <svg className="w-4.5 h-4.5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M15 7a2 2 0 012 2m-3 4H3m9 9a9 9 0 01-9-9V9a9 9 0 019-9h9a2 2 0 012 2v3m-7 7v6m-4-3h4" />
              </svg>
            </div>
            <span className="font-display font-bold text-lg tracking-tight text-zinc-900 dark:text-white">
              Clear<span className="text-primary">Hire</span>
            </span>
          </div>

          <div className="text-center space-y-1">
            <h3 className="text-xl font-bold text-zinc-900 dark:text-white">
              {authView === 'login' ? 'Recruiter Login' : 'Recruiter Registration'}
            </h3>
            <p className="text-xs text-zinc-400">
              {authView === 'login' ? 'Access your recruiter workspace' : 'Create a recruiter workspace account'}
            </p>
          </div>

          {authError && (
            <div className={`p-3.5 rounded-xl text-xs font-semibold border ${
              authError.includes('successful')
                ? 'bg-accent/5 border-accent/15 text-accent'
                : 'bg-red-500/5 border-red-500/10 text-red-500'
            }`}>
              {authError}
            </div>
          )}

          <form onSubmit={authView === 'login' ? handleLogin : handleRegister} className="space-y-4">
            {authView === 'register' && (
              <>
                <div className="space-y-1.5">
                  <label className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide">Company Name</label>
                  <input
                    type="text"
                    required
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    className="w-full text-xs px-3.5 py-2.5 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                    placeholder="e.g. OpenAI"
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide">Company Industry</label>
                  <input
                    type="text"
                    required
                    value={companyIndustry}
                    onChange={(e) => setCompanyIndustry(e.target.value)}
                    className="w-full text-xs px-3.5 py-2.5 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                    placeholder="e.g. Technology"
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide">Full Name</label>
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="w-full text-xs px-3.5 py-2.5 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                    placeholder="Sarah Jenkins"
                  />
                </div>
              </>
            )}

            <div className="space-y-1.5">
              <label className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full text-xs px-3.5 py-2.5 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                placeholder="sarah@company.com"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full text-xs px-3.5 py-2.5 rounded-xl border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                placeholder="••••••••"
              />
            </div>

            <button
              type="submit"
              disabled={authLoading}
              className="w-full bg-primary hover:bg-primary-hover text-white text-xs font-bold py-3.5 rounded-xl transition-all cursor-pointer flex items-center justify-center"
            >
              {authLoading ? 'Processing...' : authView === 'login' ? 'Log In' : 'Register'}
            </button>
          </form>

          <div className="text-center pt-2 space-y-4">
            <button
              onClick={() => {
                setAuthView(authView === 'login' ? 'register' : 'login')
                setAuthError(null)
              }}
              type="button"
              className="text-xs text-primary hover:underline cursor-pointer font-semibold"
            >
              {authView === 'login' ? "Don't have an account? Register" : 'Already have an account? Login'}
            </button>

            <div className="relative flex py-2 items-center">
              <div className="flex-grow border-t border-zinc-200 dark:border-zinc-800"></div>
              <span className="flex-shrink mx-4 text-[10px] font-bold text-zinc-400 uppercase tracking-widest">Or</span>
              <div className="flex-grow border-t border-zinc-200 dark:border-zinc-800"></div>
            </div>

            <button
              type="button"
              onClick={handleTryDemo}
              disabled={authLoading}
              className="w-full bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 border border-zinc-200 dark:border-zinc-800 text-zinc-800 dark:text-zinc-200 text-xs font-bold py-3.5 rounded-xl transition-all cursor-pointer flex items-center justify-center gap-2"
            >
              <Sparkles className="w-4 h-4 text-accent animate-pulse" />
              <span>Explore Demo Account</span>
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950 text-zinc-900 dark:text-zinc-50 flex">
      {/* Sidebar Navigation */}
      <aside className="hidden lg:flex flex-col justify-between w-64 border-r border-gray-200/80 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-6 flex-shrink-0">
        <div className="space-y-8">
          {/* Logo */}
          <div className="flex items-center gap-2.5 cursor-pointer" onClick={onGoToHome}>
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center shadow-md shadow-primary/10">
              <svg className="w-4.5 h-4.5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M15 7a2 2 0 012 2m-3 4H3m9 9a9 9 0 01-9-9V9a9 9 0 019-9h9a2 2 0 012 2v3m-7 7v6m-4-3h4" />
              </svg>
            </div>
            <span className="font-display font-bold text-lg tracking-tight text-zinc-900 dark:text-white">
              Clear<span className="text-primary">Hire</span>
            </span>
          </div>

          {/* Menu */}
          <div className="space-y-1.5">
            <span className="text-[10px] font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-widest block px-3 mb-2">
              Navigation
            </span>
            {menuItems.map((item) => (
              <button
                key={item.name}
                type="button"
                onClick={() => setSubView(item.view)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-semibold transition-colors text-left cursor-pointer ${
                  subView === item.view
                    ? 'bg-primary/10 text-primary'
                    : 'text-zinc-500 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-900/60 hover:text-zinc-800 dark:hover:text-zinc-200'
                }`}
              >
                {item.icon}
                <span>{item.name}</span>
              </button>
            ))}
          </div>

          {/* Help & Tour trigger */}
          <div className="pt-4 border-t border-gray-100 dark:border-zinc-900 space-y-1.5">
            <span className="text-[10px] font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-widest block px-3 mb-2">
              Support
            </span>
            <button
              type="button"
              onClick={handleRestartTour}
              className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-semibold text-zinc-500 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-900/60 hover:text-primary transition-colors text-left cursor-pointer"
            >
              <HelpCircle className="w-4 h-4" />
              <span>Help & Product Tour</span>
            </button>
          </div>
        </div>

        {/* Profile / Footer */}
        <div className="border-t border-gray-100 dark:border-zinc-900 pt-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5 text-left">
            <div className="w-8.5 h-8.5 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-xs">
              {recruiterInfo?.name?.substring(0, 1) || 'R'}
            </div>
            <div>
              <div className="text-xs font-bold text-zinc-900 dark:text-white">{recruiterInfo?.name || 'Recruiter'} 👋</div>
              <div className="text-[10px] text-zinc-400">{recruiterInfo?.email || 'Acme TA'}</div>
            </div>
          </div>
          
          <button
            onClick={handleLogout}
            type="button"
            className="p-1.5 rounded-lg border border-gray-150 dark:border-zinc-900 hover:bg-zinc-50 dark:hover:bg-zinc-900 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 transition-colors cursor-pointer"
            aria-label="Logout"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        
        {/* Top Header Bar */}
        <header className="h-16 border-b border-gray-200/80 dark:border-zinc-900 bg-white/70 dark:bg-zinc-950/70 backdrop-blur-md px-6 md:px-8 flex items-center justify-between sticky top-0 z-40">
          {/* Company switcher */}
          <div className="flex items-center gap-4 flex-1">
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-gray-200/60 dark:border-zinc-800 bg-zinc-50/50 dark:bg-zinc-900/50 text-xs font-semibold">
              <span className="w-2.5 h-2.5 rounded-full bg-accent animate-pulse" />
              <span>Workspace</span>
            </div>
          </div>

          {/* Right Header items */}
          <div className="flex items-center gap-3">
            {/* Help / Restart Tour */}
            <div className="relative">
              <button
                data-tour="help-menu-btn"
                onClick={() => {
                  setShowHelpMenu(!showHelpMenu)
                  setShowNotifications(false)
                  setShowProfileMenu(false)
                }}
                type="button"
                className="p-2.5 rounded-xl border border-gray-200/60 dark:border-white/10 bg-white/60 dark:bg-zinc-900/60 text-zinc-700 dark:text-zinc-300 hover:border-primary/30 hover:text-primary transition-all cursor-pointer"
                aria-label="Help and product tour"
                title="Help & Product Tour"
              >
                <HelpCircle className="w-4 h-4" />
              </button>

              <AnimatePresence>
                {showHelpMenu && (
                  <>
                    <div className="fixed inset-0 z-30" onClick={() => setShowHelpMenu(false)} />
                    <motion.div
                      initial={{ opacity: 0, y: 10, scale: 0.95 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: 10, scale: 0.95 }}
                      transition={{ duration: 0.2 }}
                      className="absolute right-0 mt-2 w-72 rounded-2xl border border-gray-150 dark:border-zinc-900 bg-white dark:bg-zinc-950 shadow-premium p-4 z-40 text-left space-y-3"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center justify-between">
                          <h4 className="text-xs font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-wider">
                            Help & Onboarding
                          </h4>
                          <span className="text-[10px] font-bold text-primary">
                            {onboardingStatus === 'completed' ? 6 : Math.min(onboardingStep, 6)}/6
                          </span>
                        </div>
                        <p className="text-xs text-zinc-600 dark:text-zinc-300 leading-relaxed">
                          Tips appear step-by-step as you explore ClearHire. Jump to any step below or restart from the beginning.
                        </p>
                      </div>

                      <div className="space-y-1 border-t border-gray-100 dark:border-zinc-900/60 pt-2.5">
                        {tourSteps.map((s, idx) => {
                          const done = onboardingStatus === 'completed' || idx < onboardingStep
                          return (
                            <button
                              key={s.id}
                              type="button"
                              onClick={() => handleOpenTourStep(idx)}
                              className="w-full flex items-center gap-2 px-2 py-1.5 rounded-lg text-[11px] font-medium hover:bg-zinc-50 dark:hover:bg-zinc-900/60 transition-colors text-left cursor-pointer"
                            >
                              <span className={`w-4 h-4 rounded-full flex items-center justify-center flex-shrink-0 border text-[9px] font-bold ${
                                done
                                  ? 'bg-accent/15 border-accent/30 text-accent'
                                  : 'bg-zinc-100 dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 text-zinc-400'
                              }`}>
                                {done ? <Check className="w-2.5 h-2.5" /> : idx + 1}
                              </span>
                              <span className={done ? 'text-zinc-400 line-through' : 'text-zinc-700 dark:text-zinc-200'}>
                                {s.title}
                              </span>
                            </button>
                          )
                        })}
                      </div>

                      <button
                        type="button"
                        onClick={() => {
                          setShowHelpMenu(false)
                          setSubView('security')
                        }}
                        className="w-full inline-flex items-center justify-center gap-2 px-3.5 py-2 rounded-xl border border-gray-200 dark:border-zinc-800 hover:bg-zinc-50 dark:hover:bg-zinc-900 text-zinc-700 dark:text-zinc-200 text-xs font-semibold transition-all cursor-pointer"
                      >
                        <ShieldCheck className="w-3.5 h-3.5 text-accent" />
                        Security & Privacy Center
                      </button>

                      <button
                        type="button"
                        onClick={handleRestartTour}
                        className="w-full inline-flex items-center justify-center gap-2 px-3.5 py-2.5 rounded-xl bg-primary hover:bg-primary-hover text-white text-xs font-bold shadow-sm transition-all cursor-pointer"
                      >
                        <RotateCcw className="w-3.5 h-3.5" />
                        Restart Product Tour
                      </button>
                    </motion.div>
                  </>
                )}
              </AnimatePresence>
            </div>

            <ThemeToggle darkMode={darkMode} toggleDarkMode={toggleDarkMode} />

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={() => setShowNotifications(!showNotifications)}
                type="button"
                className="relative p-2.5 rounded-xl border border-gray-200/60 dark:border-white/10 bg-white/60 dark:bg-zinc-900/60 text-zinc-700 dark:text-zinc-350 hover:border-primary/20 transition-all cursor-pointer"
                aria-label="View notifications"
              >
                <Bell className="w-4 h-4" />
                <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-primary" />
              </button>

              <AnimatePresence>
                {showNotifications && (
                  <>
                    <div className="fixed inset-0 z-30" onClick={() => setShowNotifications(false)} />
                    <motion.div
                      initial={{ opacity: 0, y: 10, scale: 0.95 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: 10, scale: 0.95 }}
                      transition={{ duration: 0.2 }}
                      className="absolute right-0 mt-2 w-72 rounded-2xl border border-gray-150 dark:border-zinc-900 bg-white dark:bg-zinc-950 shadow-premium p-4 z-40 text-left space-y-3"
                    >
                      <h4 className="text-xs font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-wider">
                        Notifications
                      </h4>
                      <div className="space-y-2">
                        {notifications.map((notif, idx) => (
                          <div key={idx} className="text-xs border-b border-gray-55 dark:border-zinc-900/60 pb-2 space-y-0.5">
                            <p className="font-semibold text-zinc-700 dark:text-zinc-350 leading-snug">{notif.text}</p>
                            <span className="text-[10px] text-zinc-400 block">{notif.time}</span>
                          </div>
                        ))}
                      </div>
                    </motion.div>
                  </>
                )}
              </AnimatePresence>
            </div>

            <div className="relative">
              <button
                onClick={() => setShowProfileMenu(!showProfileMenu)}
                type="button"
                className="w-8.5 h-8.5 rounded-full bg-zinc-150 dark:bg-zinc-800 flex items-center justify-center font-bold text-xs text-zinc-700 dark:text-zinc-200 border border-gray-100 dark:border-zinc-900 hover:border-primary/25 cursor-pointer focus:outline-none transition-all"
                aria-label="User profile menu"
              >
                {recruiterInfo?.name?.substring(0, 2) || 'TA'}
              </button>

              <AnimatePresence>
                {showProfileMenu && (
                  <>
                    <div className="fixed inset-0 z-35" onClick={() => setShowProfileMenu(false)} />
                    <motion.div
                      initial={{ opacity: 0, y: 10, scale: 0.95 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: 10, scale: 0.95 }}
                      transition={{ duration: 0.2 }}
                      className="absolute right-0 mt-2 w-48 rounded-2xl border border-gray-150 dark:border-zinc-900 bg-white dark:bg-zinc-950 shadow-premium p-4 z-40 text-left space-y-3"
                    >
                      <div>
                        <div className="text-xs font-bold text-zinc-900 dark:text-white leading-tight">
                          {recruiterInfo?.name || 'Recruiter'}
                        </div>
                        <div className="text-[10px] text-zinc-400 dark:text-zinc-500 mt-0.5 truncate">
                          {recruiterInfo?.email || 'recruiter@company.com'}
                        </div>
                      </div>
                      
                      <div className="border-t border-gray-100 dark:border-zinc-900/60 pt-2">
                        <button
                          onClick={() => {
                            setShowProfileMenu(false)
                            handleLogout()
                          }}
                          type="button"
                          className="w-full text-left text-xs font-semibold text-red-500 hover:text-red-650 hover:bg-red-50/10 dark:hover:bg-red-950/20 py-1.5 px-2 rounded-lg transition-colors cursor-pointer"
                        >
                          Log Out
                        </button>
                      </div>
                    </motion.div>
                  </>
                )}
              </AnimatePresence>
            </div>
          </div>
        </header>

        {/* Dashboard Content Container */}
        <div className="p-6 md:p-8 space-y-8 overflow-y-auto max-h-[calc(100vh-64px)] no-scrollbar text-left">
          
          {campaignsLoading ? (
            <div className="flex flex-col items-center justify-center py-20 gap-4">
              <div className="w-8 h-8 border-4 border-primary border-t-transparent rounded-full animate-spin" />
              <p className="text-xs text-zinc-400">Syncing campaigns...</p>
            </div>
          ) : subView === 'overview' ? (
            /* OVERVIEW SCREEN */
            <>
              {/* Top Greeting row */}
              <div
                data-tour="dashboard-overview"
                className="flex flex-col md:flex-row md:items-center justify-between gap-4 rounded-2xl p-1"
              >
                <div>
                  <h2 className="text-2xl font-display font-extrabold text-zinc-900 dark:text-white">
                    Welcome back, {recruiterInfo?.name || 'Recruiter'} 👋
                  </h2>
                  <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
                    Manage your hiring campaigns and candidate transparency reports.
                  </p>
                </div>
                
                <button
                  onClick={() => setIsModalOpen(true)}
                  type="button"
                  className="bg-primary hover:bg-primary-hover text-white text-xs font-bold px-4 py-3 rounded-xl flex items-center justify-center gap-1.5 shadow-md shadow-primary/10 cursor-pointer self-start md:self-auto"
                >
                  <Plus className="w-4 h-4" /> Create Hiring Campaign
                </button>
              </div>

              {isEmptyState ? (
                /* ELEGANT EMPTY STATE ONBOARDING */
                <motion.div
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="rounded-3xl border border-dashed border-gray-300 dark:border-zinc-800 bg-white/50 dark:bg-zinc-950/20 backdrop-blur-xl p-10 md:p-16 flex flex-col items-center text-center max-w-2xl mx-auto space-y-6"
                >
                  <div className="w-16 h-16 rounded-2xl bg-primary/10 text-primary flex items-center justify-center">
                    <FolderOpen className="w-8 h-8" />
                  </div>
                  
                  <div className="space-y-2">
                    <h3 className="text-xl font-display font-extrabold text-zinc-900 dark:text-white">
                      Create your first hiring campaign
                    </h3>
                    <p className="text-sm text-zinc-500 dark:text-zinc-400 max-w-md leading-relaxed">
                      ClearHire generates transparent candidate reports from raw assessments. Define a rubric framework, sync candidates, and publish feedback in minutes.
                    </p>
                  </div>

                  <button
                    onClick={() => setIsModalOpen(true)}
                    type="button"
                    className="bg-primary hover:bg-primary-hover text-white text-xs font-bold px-5 py-3.5 rounded-xl flex items-center gap-1.5 shadow-md shadow-primary/10 cursor-pointer"
                  >
                    <Sparkles className="w-4 h-4 text-accent" /> Create First Campaign <ArrowRight className="w-4 h-4" />
                  </button>
                </motion.div>
              ) : (
                /* POPULATED DASHBOARD VIEW */
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
                  {/* Left: Campaigns list */}
                  <div className="lg:col-span-8 space-y-6">
                    <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4">
                      <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white">
                        Hiring Campaigns
                      </h3>
                      
                      <div className="overflow-x-auto">
                        <table className="w-full text-xs text-left">
                          <thead>
                            <tr className="border-b border-gray-100 dark:border-zinc-900 text-zinc-400 dark:text-zinc-500 pb-2">
                              <th className="py-2.5 font-bold uppercase tracking-wider">Role Title</th>
                              <th className="py-2.5 font-bold uppercase tracking-wider">Department</th>
                              <th className="py-2.5 font-bold uppercase tracking-wider">Rubric Status</th>
                              <th className="py-2.5 font-bold uppercase tracking-wider">Rubric Version</th>
                              <th className="py-2.5 font-bold uppercase tracking-wider">Action</th>
                            </tr>
                          </thead>
                          <tbody>
                            {campaigns.map((camp, idx) => (
                              <tr key={camp.id} className="border-b border-gray-50 dark:border-zinc-900/60 hover:bg-zinc-50/50 dark:hover:bg-zinc-900/20 transition-colors">
                                <td className="py-3.5 font-semibold text-zinc-800 dark:text-zinc-200">{camp.title}</td>
                                <td className="py-3.5 text-zinc-550 dark:text-zinc-400">{camp.department}</td>
                                <td className="py-3.5">
                                  <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                                    camp.rubric_status === 'approved'
                                      ? 'bg-accent/5 border-accent/15 text-accent'
                                      : 'bg-amber-500/5 border-amber-500/10 text-amber-500'
                                  }`}>
                                    {camp.rubric_status?.toUpperCase() || 'DRAFT'}
                                  </span>
                                </td>
                                <td className="py-3.5 font-mono text-zinc-650 dark:text-zinc-400">v{camp.rubric_version || 0}</td>
                                <td className="py-3.5">
                                  <button
                                    data-tour={idx === 0 ? 'manage-campaign-btn' : undefined}
                                    onClick={() => viewCampaignDetail(camp.id)}
                                    className="text-[10px] font-bold text-primary hover:underline cursor-pointer"
                                  >
                                    Manage
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>

                  {/* Right Panel: Satisfaction & Funnel Stats */}
                  <div className="lg:col-span-4 space-y-6">
                    <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4">
                      <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white">
                        Hiring FunnelProgression
                      </h3>
                      <div className="space-y-3.5">
                        {[
                          { stage: 'Applications Received', count: 480, pct: 100 },
                          { stage: 'Assessments Finished', count: 210, pct: 43 },
                          { stage: 'AI Evaluations Complete', count: 184, pct: 38 },
                          { stage: 'Offers Released', count: 18, pct: 3.7 }
                        ].map((stage, idx) => (
                          <div key={idx} className="space-y-1 text-xs">
                            <div className="flex justify-between items-center text-zinc-700 dark:text-zinc-300">
                              <span className="font-semibold">{stage.stage}</span>
                              <span className="font-bold text-zinc-900 dark:text-white font-mono">{stage.count}</span>
                            </div>
                            <div className="h-1.5 w-full bg-gray-100 dark:bg-zinc-900 rounded-full overflow-hidden">
                              <div className="h-full bg-primary rounded-full" style={{ width: `${stage.pct}%` }} />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </>
          ) : subView === 'campaigns' ? (
            /* CAMPAIGNS SUBVIEW */
            <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-6">
              <div className="flex justify-between items-center">
                <h3 className="text-lg font-display font-bold text-zinc-900 dark:text-white">Hiring Campaigns</h3>
                <button
                  data-tour="create-campaign-btn"
                  onClick={() => setIsModalOpen(true)}
                  className="bg-primary hover:bg-primary-hover text-white text-xs font-bold px-3 py-2 rounded-xl flex items-center gap-1 shadow-md cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" /> Create Campaign
                </button>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="border-b border-gray-150 dark:border-zinc-900 text-zinc-400 dark:text-zinc-500 pb-2">
                      <th className="py-2.5 font-bold uppercase tracking-wider">Campaign Title</th>
                      <th className="py-2.5 font-bold uppercase tracking-wider">Department</th>
                      <th className="py-2.5 font-bold uppercase tracking-wider">Assessment Source</th>
                      <th className="py-2.5 font-bold uppercase tracking-wider">Status</th>
                      <th className="py-2.5 font-bold uppercase tracking-wider">Rubric Version</th>
                      <th className="py-2.5 font-bold uppercase tracking-wider">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {campaigns.map((camp, idx) => (
                      <tr key={camp.id} className="border-b border-gray-50 dark:border-zinc-900/60 hover:bg-zinc-50/50 dark:hover:bg-zinc-900/20 transition-colors">
                        <td className="py-3.5 font-bold text-zinc-800 dark:text-zinc-200">{camp.title}</td>
                        <td className="py-3.5 text-zinc-550 dark:text-zinc-400">{camp.department}</td>
                        <td className="py-3.5 text-zinc-550 dark:text-zinc-400">{camp.assessment_source}</td>
                        <td className="py-3.5">
                          <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                            camp.rubric_status === 'approved'
                              ? 'bg-accent/5 border-accent/15 text-accent'
                              : 'bg-amber-500/5 border-amber-500/10 text-amber-500'
                          }`}>
                            {camp.rubric_status || 'draft'}
                          </span>
                        </td>
                        <td className="py-3.5 font-mono text-zinc-600 dark:text-zinc-400">v{camp.rubric_version || 0}</td>
                        <td className="py-3.5">
                          <button
                            data-tour={idx === 0 ? 'manage-campaign-btn' : undefined}
                            onClick={() => viewCampaignDetail(camp.id)}
                            className="text-xs font-semibold text-primary hover:underline cursor-pointer"
                          >
                            Manage
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : subView === 'candidates' ? (
            /* CANDIDATES DIRECT VIEW */
            <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4">
              <h3 className="text-lg font-display font-bold text-zinc-900 dark:text-white">Active Candidates</h3>
              <p className="text-xs text-zinc-500">Select a campaign first to manage candidate assessments and view AI evaluations.</p>
              <button
                onClick={() => setSubView('campaigns')}
                className="bg-primary text-white text-xs font-bold px-4 py-2.5 rounded-xl cursor-pointer"
              >
                Go to Campaigns List
              </button>
            </div>
          ) : subView === 'campaign-detail' && selectedCampaignDetail ? (
            /* CAMPAIGN DETAIL & RUBRIC WORKSPACE */
            <div className="space-y-8">
              {/* Header and Details card */}
              <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-6 shadow-premium space-y-4">
                <div className="flex justify-between items-start">
                  <div className="space-y-1">
                    <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-widest block">Hiring Campaign</span>
                    <h2 className="text-2xl font-display font-extrabold text-zinc-900 dark:text-white">
                      {selectedCampaignDetail.title}
                    </h2>
                    <p className="text-xs text-zinc-500 dark:text-zinc-400">
                      Department: {selectedCampaignDetail.department} &bull; Assessment Source: {selectedCampaignDetail.assessment_source}
                    </p>
                  </div>
                  
                  <button
                    onClick={() => setSubView('campaigns')}
                    className="text-xs text-zinc-400 hover:text-zinc-800 dark:hover:text-white flex items-center gap-1 cursor-pointer"
                  >
                    <ArrowLeft className="w-3.5 h-3.5" /> Back to Campaigns
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 border-t border-gray-100 dark:border-zinc-900 pt-4 text-xs">
                  <div>
                    <h4 className="font-bold text-zinc-800 dark:text-zinc-200 mb-1">Job Description</h4>
                    <p className="text-zinc-500 dark:text-zinc-400 leading-relaxed bg-zinc-50 dark:bg-zinc-900/40 p-3.5 rounded-xl border border-gray-150 dark:border-zinc-900">
                      {selectedCampaignDetail.job_description || 'Not provided.'}
                    </p>
                  </div>
                  <div>
                    <h4 className="font-bold text-zinc-800 dark:text-zinc-200 mb-1">Hiring Notes</h4>
                    <p className="text-zinc-500 dark:text-zinc-400 leading-relaxed bg-zinc-50 dark:bg-zinc-900/40 p-3.5 rounded-xl border border-gray-150 dark:border-zinc-900">
                      {selectedCampaignDetail.hiring_notes || 'Not provided.'}
                    </p>
                  </div>
                </div>
              </div>

              {/* Rubric Review Workspace */}
              <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-6 shadow-premium space-y-6">
                <div className="flex justify-between items-center pb-4 border-b border-gray-100 dark:border-zinc-900">
                  <div className="space-y-1">
                    <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2">
                      <Scale className="w-5 h-5 text-primary" /> Evaluation Criteria Rubric
                    </h3>
                    <p className="text-xs text-zinc-400">
                      Review, edit, and approve the rubric before triggering AI evaluations.
                    </p>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className={`px-2.5 py-1 rounded-xl text-[10px] font-bold border uppercase tracking-wider ${
                      selectedCampaignDetail.rubric_status === 'approved'
                        ? 'bg-accent/10 border-accent/20 text-accent'
                        : 'bg-amber-500/10 border-amber-500/20 text-amber-500'
                    }`}>
                      {selectedCampaignDetail.rubric_status || 'draft'} (v{selectedCampaignDetail.rubric_version || 0})
                    </span>

                    {!selectedCampaignDetail.evaluation_rubric && (
                      <button
                        onClick={generateRubric}
                        className="bg-primary hover:bg-primary-hover text-white text-xs font-bold px-4 py-2 rounded-xl flex items-center gap-1.5 shadow-md"
                      >
                        <Sparkles className="w-4 h-4 text-accent" /> Generate AI Rubric
                      </button>
                    )}

                    {selectedCampaignDetail.evaluation_rubric && !isEditingRubric && (
                      <>
                        <button
                          onClick={() => setIsEditingRubric(true)}
                          className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:bg-zinc-50 dark:hover:bg-zinc-900 text-xs font-bold text-zinc-700 dark:text-zinc-300 transition-colors"
                        >
                          Edit Rubric
                        </button>
                        {selectedCampaignDetail.rubric_status !== 'approved' && (
                          <button
                            onClick={approveRubric}
                            className="bg-accent hover:bg-accent/90 text-white text-xs font-bold px-4 py-2 rounded-xl shadow-md"
                          >
                            Approve Rubric
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>

                {/* Rubric View vs Edit Panel */}
                {selectedCampaignDetail.evaluation_rubric ? (
                  isEditingRubric ? (
                    /* EDIT RUBRIC FORM */
                    <div className="space-y-5 text-xs">
                      <div className="grid grid-cols-4 gap-4">
                        <div className="col-span-4 font-bold text-zinc-800 dark:text-zinc-200">Category Weights (%)</div>
                        <div>
                          <span className="text-[10px] text-zinc-400 block mb-1">Technical Skills</span>
                          <input
                            type="number"
                            value={editWeightsTech}
                            onChange={(e) => setEditWeightsTech(Number(e.target.value))}
                            className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                          />
                        </div>
                        <div>
                          <span className="text-[10px] text-zinc-400 block mb-1">Problem Solving</span>
                          <input
                            type="number"
                            value={editWeightsProblem}
                            onChange={(e) => setEditWeightsProblem(Number(e.target.value))}
                            className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                          />
                        </div>
                        <div>
                          <span className="text-[10px] text-zinc-400 block mb-1">Communication</span>
                          <input
                            type="number"
                            value={editWeightsComm}
                            onChange={(e) => setEditWeightsComm(Number(e.target.value))}
                            className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                          />
                        </div>
                        <div>
                          <span className="text-[10px] text-zinc-400 block mb-1">Project/Exp</span>
                          <input
                            type="number"
                            value={editWeightsProj}
                            onChange={(e) => setEditWeightsProj(Number(e.target.value))}
                            className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                          />
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-4">
                        <div>
                          <label className="font-bold text-zinc-800 dark:text-zinc-200 block mb-1">Min Coding Score</label>
                          <input
                            type="number"
                            value={editMinCoding}
                            onChange={(e) => setEditMinCoding(Number(e.target.value))}
                            className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                          />
                        </div>
                        <div>
                          <label className="font-bold text-zinc-800 dark:text-zinc-200 block mb-1">Min Overall Score</label>
                          <input
                            type="number"
                            value={editMinOverall}
                            onChange={(e) => setEditMinOverall(Number(e.target.value))}
                            className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                          />
                        </div>
                      </div>

                      <div className="space-y-1.5">
                        <label className="font-bold text-zinc-800 dark:text-zinc-200 block">Mandatory Skills (Comma separated)</label>
                        <input
                          type="text"
                          value={editMandatorySkills}
                          onChange={(e) => setEditMandatorySkills(e.target.value)}
                          className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="font-bold text-zinc-800 dark:text-zinc-200 block">Preferred Skills (Comma separated)</label>
                        <input
                          type="text"
                          value={editPreferredSkills}
                          onChange={(e) => setEditPreferredSkills(e.target.value)}
                          className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label className="font-bold text-zinc-800 dark:text-zinc-200 block">Evaluation Guidelines</label>
                        <textarea
                          rows={3}
                          value={editGuidelines}
                          onChange={(e) => setEditGuidelines(e.target.value)}
                          className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                        />
                      </div>

                      <div className="flex gap-2 justify-end pt-2">
                        <button
                          onClick={() => setIsEditingRubric(false)}
                          className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-zinc-700 dark:text-zinc-300 font-bold"
                        >
                          Cancel
                        </button>
                        <button
                          onClick={saveRubricEdits}
                          className="bg-primary text-white text-xs font-bold px-4 py-2 rounded-xl"
                        >
                          Save Rubric Draft
                        </button>
                      </div>
                    </div>
                  ) : (
                    /* VIEW RUBRIC DETAILS */
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-xs text-left">
                      {/* Weights & Minimums */}
                      <div className="bg-zinc-50 dark:bg-zinc-900/30 p-4 rounded-xl border border-gray-150 dark:border-zinc-900/80 space-y-4">
                        <div>
                          <h4 className="font-bold text-zinc-850 dark:text-white mb-2 uppercase tracking-wide text-[10px] text-zinc-400">
                            Weights Breakdown
                          </h4>
                          <div className="space-y-1.5 font-semibold text-zinc-650 dark:text-zinc-300">
                            <div className="flex justify-between"><span>Technical Skills</span><span className="font-mono">{selectedCampaignDetail.evaluation_rubric.weights?.technical}%</span></div>
                            <div className="flex justify-between"><span>Problem Solving</span><span className="font-mono">{selectedCampaignDetail.evaluation_rubric.weights?.problem_solving}%</span></div>
                            <div className="flex justify-between"><span>Communication</span><span className="font-mono">{selectedCampaignDetail.evaluation_rubric.weights?.communication}%</span></div>
                            <div className="flex justify-between"><span>Projects / Experience</span><span className="font-mono">{selectedCampaignDetail.evaluation_rubric.weights?.projects}%</span></div>
                          </div>
                        </div>

                        <div className="pt-3 border-t border-gray-150 dark:border-zinc-900">
                          <h4 className="font-bold text-zinc-850 dark:text-white mb-2 uppercase tracking-wide text-[10px] text-zinc-400">
                            Minimum Pass Scores
                          </h4>
                          <div className="space-y-1.5 font-semibold text-zinc-650 dark:text-zinc-300">
                            <div className="flex justify-between"><span>Minimum Coding Score</span><span className="font-mono">{selectedCampaignDetail.evaluation_rubric.minimum_scores?.coding || 0}/100</span></div>
                            <div className="flex justify-between"><span>Minimum Overall Score</span><span className="font-mono">{selectedCampaignDetail.evaluation_rubric.minimum_scores?.overall || 0}/100</span></div>
                          </div>
                        </div>
                      </div>

                      {/* Skills lists */}
                      <div className="bg-zinc-50 dark:bg-zinc-900/30 p-4 rounded-xl border border-gray-150 dark:border-zinc-900/80 space-y-4 col-span-1 md:col-span-2">
                        <div>
                          <h4 className="font-bold text-red-400 mb-2 uppercase tracking-wide text-[10px]">
                            Mandatory Requirements (Must Have)
                          </h4>
                          <div className="flex flex-wrap gap-1.5">
                            {selectedCampaignDetail.evaluation_rubric.mandatory_skills?.map((s: string) => (
                              <span key={s} className="px-2.5 py-1 rounded-lg bg-red-500/5 border border-red-500/10 text-red-400 font-bold text-[10px]">
                                {s}
                              </span>
                            ))}
                            {(!selectedCampaignDetail.evaluation_rubric.mandatory_skills || selectedCampaignDetail.evaluation_rubric.mandatory_skills.length === 0) && (
                              <span className="text-zinc-400 italic">None defined</span>
                            )}
                          </div>
                        </div>

                        <div className="pt-3 border-t border-gray-150 dark:border-zinc-900">
                          <h4 className="font-bold text-zinc-400 mb-2 uppercase tracking-wide text-[10px]">
                            Preferred Criteria (Nice to Have)
                          </h4>
                          <div className="flex flex-wrap gap-1.5">
                            {selectedCampaignDetail.evaluation_rubric.preferred_skills?.map((s: string) => (
                              <span key={s} className="px-2.5 py-1 rounded-lg bg-zinc-200 dark:bg-zinc-900 border border-gray-250 dark:border-zinc-800 text-zinc-600 dark:text-zinc-400 font-semibold text-[10px]">
                                {s}
                              </span>
                            ))}
                            {(!selectedCampaignDetail.evaluation_rubric.preferred_skills || selectedCampaignDetail.evaluation_rubric.preferred_skills.length === 0) && (
                              <span className="text-zinc-400 italic">None defined</span>
                            )}
                          </div>
                        </div>

                        <div className="pt-3 border-t border-gray-150 dark:border-zinc-900">
                          <h4 className="font-bold text-zinc-850 dark:text-white mb-1.5 uppercase tracking-wide text-[10px] text-zinc-400">
                            Guidelines
                          </h4>
                          <p className="text-zinc-600 dark:text-zinc-400 leading-relaxed font-medium">
                            {selectedCampaignDetail.evaluation_rubric.evaluation_guidelines}
                          </p>
                        </div>
                      </div>
                    </div>
                  )
                ) : (
                  <div className="flex flex-col items-center justify-center p-8 bg-zinc-50 dark:bg-zinc-900/20 border border-dashed border-gray-200 dark:border-zinc-900 rounded-xl space-y-3">
                    <div className="w-10 h-10 bg-primary/10 rounded-full flex items-center justify-center text-primary">
                      <Sparkles className="w-5 h-5" />
                    </div>
                    <p className="text-xs text-zinc-400 text-center max-w-sm">
                      There is no active evaluation rubric for this campaign. Generate one using the AI tool or define manual parameters.
                    </p>
                    <button
                      onClick={generateRubric}
                      className="bg-primary hover:bg-primary-hover text-white text-xs font-bold px-4 py-2.5 rounded-xl cursor-pointer"
                    >
                      Generate Suggested AI Rubric
                    </button>
                  </div>
                )}
              </div>

              {/* Bulk Import Assessment Scores */}
              <div
                data-tour="add-candidate-panel"
                className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4 text-left"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2">
                      <UploadCloud className="w-4 h-4 text-primary" />
                      Import Assessment Scores
                    </h3>
                    <p className="text-xs text-zinc-400 mt-0.5">
                      Upload a CSV, Excel (.xlsx), or JSON file to import all candidates and scores in one step.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={handleLoadSampleCsv}
                      className="text-[11px] font-bold text-primary bg-primary/10 hover:bg-primary/15 border border-primary/20 px-3 py-1.5 rounded-xl cursor-pointer transition-colors"
                    >
                      Load Sample CSV
                    </button>
                    <button
                      type="button"
                      onClick={handleDownloadSampleCsv}
                      className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-zinc-600 dark:text-zinc-300 border border-gray-200 dark:border-zinc-800 hover:bg-zinc-50 dark:hover:bg-zinc-900 px-3 py-1.5 rounded-xl cursor-pointer transition-colors"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Template
                    </button>
                  </div>
                </div>

                <form onSubmit={handleBulkImport} className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
                  <div
                    onDragOver={(e) => {
                      e.preventDefault()
                      setImportDragging(true)
                    }}
                    onDragLeave={() => setImportDragging(false)}
                    onDrop={(e) => {
                      e.preventDefault()
                      setImportDragging(false)
                      const dropped = e.dataTransfer.files?.[0]
                      if (dropped) {
                        setImportFile(dropped)
                        setImportError(null)
                        setImportSummary(null)
                      }
                    }}
                    onClick={() => importFileInputRef.current?.click()}
                    className={`lg:col-span-9 rounded-xl border-2 border-dashed px-4 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 cursor-pointer transition-colors ${
                      importDragging
                        ? 'border-primary bg-primary/5'
                        : 'border-gray-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-zinc-900/40 hover:border-primary/40'
                    }`}
                  >
                    <input
                      ref={importFileInputRef}
                      type="file"
                      accept=".csv,.xlsx,.xls,.json"
                      className="hidden"
                      onChange={(e) => {
                        const selected = e.target.files?.[0] || null
                        setImportFile(selected)
                        setImportError(null)
                        setImportSummary(null)
                      }}
                    />
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-9 h-9 rounded-lg bg-primary/10 text-primary flex items-center justify-center flex-shrink-0">
                        <FileText className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-zinc-800 dark:text-zinc-200 truncate">
                          {importFile ? importFile.name : 'Click to upload or drag & drop assessment file'}
                        </p>
                        <p className="text-[10px] text-zinc-400">
                          {importFile
                            ? `${(importFile.size / 1024).toFixed(1)} KB ready to import`
                            : 'Expected columns: name, email, coding_score, mcq_score, problem_solving_score, communication_score, overall_score'}
                        </p>
                      </div>
                    </div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-zinc-400 flex-shrink-0">
                      CSV · XLSX · JSON
                    </span>
                  </div>

                  <button
                    type="submit"
                    disabled={!importFile || importingBulk}
                    className="lg:col-span-3 w-full bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-xs font-bold py-3.5 px-4 rounded-xl transition-all cursor-pointer flex items-center justify-center gap-1.5 shadow-sm"
                  >
                    <UploadCloud className="w-4 h-4" />
                    {importingBulk ? 'Importing...' : 'Import Scores'}
                  </button>
                </form>

                {importError && (
                  <div className="p-3 rounded-xl bg-red-500/5 border border-red-500/15 text-red-500 text-xs font-medium">
                    {importError}
                  </div>
                )}

                {importSummary && (
                  <div className="p-3.5 rounded-xl bg-accent/5 border border-accent/20 text-xs space-y-1">
                    <p className="font-bold text-accent">
                      Import complete: {importSummary.imported_candidates} new candidate{importSummary.imported_candidates === 1 ? '' : 's'},{' '}
                      {importSummary.created_assessments} assessment{importSummary.created_assessments === 1 ? '' : 's'} created,{' '}
                      {importSummary.updated_assessments} updated
                      {importSummary.skipped_rows > 0 ? `, ${importSummary.skipped_rows} skipped` : ''}.
                    </p>
                    {importSummary.errors?.length > 0 && (
                      <ul className="list-disc list-inside text-[11px] text-amber-500">
                        {importSummary.errors.map((err, i) => (
                          <li key={i}>{err}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>

              {/* Candidate Comparison (Ranked Table + Side-by-Side Chart) */}
              <CampaignComparisonSection
                comparison={campaignComparison}
                loading={comparisonLoading}
                darkMode={darkMode}
                onOpenCandidate={(candId) => viewCandidateDetail(candId)}
              />
            </div>
          ) : subView === 'candidate-detail' && selectedCandidateDetail ? (
            /* CANDIDATE DETAIL & EVALUATION */
            <div className="space-y-8">
              {/* Header metadata card */}
              <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-6 shadow-premium space-y-4">
                <div className="flex justify-between items-start">
                  <div className="space-y-1 text-left">
                    <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-widest block">Candidate Record</span>
                    <h2 className="text-2xl font-display font-extrabold text-zinc-900 dark:text-white">
                      {selectedCandidateDetail.name}
                    </h2>
                    <p className="text-xs text-zinc-500">
                      Email: {selectedCandidateDetail.email} &bull; Resume: {selectedCandidateDetail.resume_url ? (
                        <a href={selectedCandidateDetail.resume_url} target="_blank" rel="noreferrer" className="text-primary hover:underline">
                          View PDF <ExternalLink className="inline-block w-3 h-3 ml-0.5" />
                        </a>
                      ) : 'None Provided'}
                    </p>
                  </div>
                  
                  <button
                    onClick={() => viewCampaignDetail(selectedCampaignId!)}
                    className="text-xs text-zinc-400 hover:text-zinc-800 dark:hover:text-white flex items-center gap-1 cursor-pointer"
                  >
                    <ArrowLeft className="w-3.5 h-3.5" /> Back to Campaign
                  </button>
                </div>
              </div>

              {/* Evidence Sources & Evaluation Synthesis Bar */}
              <div
                data-tour="evidence-sources-bar"
                className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 shadow-premium space-y-4"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1.5 text-left">
                    <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-wider block">Candidate Evidence Sources</span>
                    <div className="flex flex-wrap items-center gap-2">
                      {/* Resume Source */}
                      <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-xl text-xs font-bold border ${
                        selectedCandidateDetail.resume_url 
                          ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500' 
                          : 'bg-zinc-100 dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 text-zinc-400'
                      }`}>
                        <FileText className="w-3.5 h-3.5" />
                        Resume {selectedCandidateDetail.resume_url ? 'Attached' : 'Missing'}
                      </span>

                      {/* Assessment Source */}
                      <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-xl text-xs font-bold border ${
                        candidateAssessments.length > 0 
                          ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500' 
                          : 'bg-zinc-100 dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 text-zinc-400'
                      }`}>
                        <CheckCircle className="w-3.5 h-3.5" />
                        Assessment ({candidateAssessments.length})
                      </span>

                      {/* Interview Source */}
                      <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-xl text-xs font-bold border ${
                        candidateInterviews.length > 0 
                          ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500' 
                          : 'bg-zinc-100 dark:bg-zinc-900 border-zinc-200 dark:border-zinc-800 text-zinc-400'
                      }`}>
                        <Mic className="w-3.5 h-3.5" />
                        Interview {candidateInterviews.length > 0 ? `(${candidateInterviews[0].status === 'analyzed' ? 'Analyzed' : 'Transcript Uploaded'})` : 'Optional'}
                      </span>
                    </div>
                  </div>

                  {/* Multi-source evaluation trigger */}
                  <div className="flex items-center gap-2.5">
                    {selectedCampaignDetail?.rubric_status === 'approved' ? (
                      <button
                        onClick={() => handleGenerateEvaluation()}
                        disabled={evaluationLoading}
                        className="bg-primary hover:bg-primary-hover text-white text-xs font-bold px-4 py-2.5 rounded-xl flex items-center gap-2 shadow-sm transition-all cursor-pointer"
                      >
                        <Sparkles className="w-4 h-4" />
                        {evaluationLoading ? 'Synthesizing Evaluation...' : candidateEvaluation ? 'Re-run Multi-Source Evaluation' : 'Generate Multi-Source Evaluation'}
                      </button>
                    ) : (
                      <span className="text-xs font-semibold text-amber-500 bg-amber-500/10 border border-amber-500/20 px-3 py-2 rounded-xl flex items-center gap-1.5">
                        <AlertTriangle className="w-4 h-4" /> Approve Campaign Rubric to Evaluate
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 text-left">
                
                {/* Left: Assessments and AI Evaluation results */}
                <div className="lg:col-span-8 space-y-6">
                  
                  {/* Assessments list */}
                  <div
                    data-tour="assessment-marks-panel"
                    className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4"
                  >
                    <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white">
                      Assessment Marks
                    </h3>
                    
                    {candidateAssessments.length === 0 ? (
                      <p className="text-xs text-zinc-400 italic">No assessment marks uploaded yet. Use the panel on the right to sync scores.</p>
                    ) : (
                      <div className="space-y-4">
                        {candidateAssessments.map((assess) => (
                          <div key={assess.id} className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900/80 bg-zinc-50 dark:bg-zinc-900/30 text-xs space-y-4">
                            <div className="flex justify-between items-center">
                              <div>
                                <span className="font-bold text-zinc-800 dark:text-zinc-200">{assess.assessment_round}</span>
                                <span className="text-[10px] text-zinc-400 block mt-0.5">Source: {assess.assessment_source}</span>
                              </div>

                              <div className="flex items-center gap-4">
                                <div className="text-right">
                                  <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Overall Marks</span>
                                  <span className="font-mono font-bold text-sm text-primary">{assess.overall_score}/100</span>
                                </div>

                                {selectedCampaignDetail?.rubric_status === 'approved' ? (
                                  candidateEvaluation ? (
                                    <span className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-[10px] font-bold bg-accent/10 border border-accent/20 text-accent uppercase tracking-wider">
                                      <CheckCircle className="w-3.5 h-3.5" /> Evaluation Generated
                                    </span>
                                  ) : (
                                    <button
                                      onClick={() => handleGenerateEvaluation(assess.id)}
                                      disabled={evaluationLoading}
                                      className="bg-primary hover:bg-primary-hover text-white text-[10px] font-bold px-3 py-2 rounded-xl flex items-center gap-1 shadow-sm cursor-pointer"
                                    >
                                      {evaluationLoading ? 'Evaluating...' : 'Run Rubric Evaluation'}
                                    </button>
                                  )
                                ) : (
                                  <span className="text-[10px] font-semibold text-amber-500 bg-amber-550/5 border border-amber-500/10 p-2 rounded-lg">
                                    Rubric Approval Required
                                  </span>
                                )}
                              </div>
                            </div>

                            <div className="grid grid-cols-4 gap-2 text-center pt-2 border-t border-gray-100 dark:border-zinc-900">
                              <div className="p-2 rounded bg-white dark:bg-zinc-950 border border-gray-100 dark:border-zinc-900">
                                <span className="text-[9px] text-zinc-400 block mb-0.5">Coding</span>
                                <span className="font-mono font-bold">{assess.coding_score}</span>
                              </div>
                              <div className="p-2 rounded bg-white dark:bg-zinc-950 border border-gray-100 dark:border-zinc-900">
                                <span className="text-[9px] text-zinc-400 block mb-0.5">MCQ</span>
                                <span className="font-mono font-bold">{assess.mcq_score}</span>
                              </div>
                              <div className="p-2 rounded bg-white dark:bg-zinc-950 border border-gray-100 dark:border-zinc-900">
                                <span className="text-[9px] text-zinc-400 block mb-0.5">Problem Solv</span>
                                <span className="font-mono font-bold">{assess.problem_solving_score}</span>
                              </div>
                              <div className="p-2 rounded bg-white dark:bg-zinc-950 border border-gray-100 dark:border-zinc-900">
                                <span className="text-[9px] text-zinc-400 block mb-0.5">Comm</span>
                                <span className="font-mono font-bold">{assess.communication_score}</span>
                              </div>
                            </div>
                            
                            {/* Evaluation Error */}
                            {evaluationError && (
                              <div className="p-3.5 bg-red-500/5 border border-red-500/10 rounded-xl text-red-500 text-xs">
                                {evaluationError}
                              </div>
                            )}

                            {/* Share Access Token Section */}
                            {candidateEvaluation && (
                              <div className="pt-4 border-t border-gray-100 dark:border-zinc-900 space-y-3">
                                <div className="flex justify-between items-center">
                                  <span className="font-bold text-zinc-800 dark:text-zinc-200">Candidate Transparency Report Sharing</span>
                                  <button
                                    data-tour="share-feedback-btn"
                                    onClick={() => handleGenerateShareToken(assess.id)}
                                    disabled={generatingShareToken}
                                    className="bg-accent hover:bg-accent/90 text-white text-[10px] font-bold px-3 py-2 rounded-xl flex items-center gap-1.5 cursor-pointer"
                                  >
                                    <Clipboard className="w-3.5 h-3.5" /> {generatingShareToken ? 'Generating...' : 'Get Secure Share Link'}
                                  </button>
                                </div>
                                {shareTokenText && (
                                  <div
                                    data-tour="share-link-box"
                                    className="flex gap-2 items-center bg-zinc-950 border border-zinc-900 p-2.5 rounded-xl select-all"
                                  >
                                    <input
                                      type="text"
                                      readOnly
                                      value={shareTokenText}
                                      className="w-full text-[10px] font-mono bg-transparent text-accent focus:outline-none border-none"
                                    />
                                    <button
                                      onClick={() => {
                                        navigator.clipboard.writeText(shareTokenText)
                                        alert('Link copied to clipboard!')
                                      }}
                                      className="text-primary hover:underline font-bold text-[10px] flex-shrink-0"
                                    >
                                      Copy
                                    </button>
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* External Assessment Details Panel */}
                  {selectedExternalAssessment && (
                    <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-6">
                      <div className="flex justify-between items-center pb-4 border-b border-gray-100 dark:border-zinc-900">
                        <div>
                          <span className="text-[9px] font-bold text-primary uppercase tracking-widest block">INTEGRATION COMPONENT</span>
                          <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2 mt-0.5">
                            <span className="w-2 h-2 rounded-full bg-primary animate-pulse" />
                            External Assessment: {selectedExternalAssessment.assessment_name}
                          </h3>
                          <p className="text-xs text-zinc-400">Imported from HackerRank webhook connector.</p>
                        </div>
                        <span className="px-3 py-1.5 rounded-xl bg-primary/10 border border-primary/20 text-primary text-xs font-bold font-mono">
                          Overall Score: {selectedExternalAssessment.overall_score}%
                        </span>
                      </div>

                      {/* Question performance table */}
                      <div className="space-y-3">
                        <h4 className="font-bold text-zinc-800 dark:text-zinc-200 text-xs text-left">Question-Level Performance</h4>
                        <div className="overflow-x-auto rounded-xl border border-gray-150 dark:border-zinc-900">
                          <table className="w-full text-left border-collapse text-xs">
                            <thead>
                              <tr className="bg-zinc-50 dark:bg-zinc-900/40 text-zinc-405 dark:text-zinc-450 text-[10px] font-bold uppercase tracking-wider border-b border-gray-150 dark:border-zinc-900">
                                <th className="p-3">Question</th>
                                <th className="p-3">Skill Category</th>
                                <th className="p-3 text-center">Score</th>
                                <th className="p-3 text-center">Tests Passed</th>
                                <th className="p-3 text-center">Time Taken</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-155 dark:divide-zinc-900 text-zinc-800 dark:text-zinc-205">
                              {selectedExternalAssessment.questions?.map((q: any, idx: number) => (
                                <tr key={idx} className="hover:bg-zinc-50/50 dark:hover:bg-zinc-900/10">
                                  <td className="p-3 font-semibold">{q.question}</td>
                                  <td className="p-3">
                                    <span className="px-2 py-0.5 rounded-lg bg-zinc-100 dark:bg-zinc-800 text-[10px] font-bold text-zinc-500 dark:text-zinc-400">
                                      {q.skill}
                                    </span>
                                  </td>
                                  <td className="p-3 text-center font-bold font-mono">{q.score}%</td>
                                  <td className="p-3 text-center font-mono">
                                    <span className={q.tests_passed === q.tests_total ? 'text-accent' : 'text-amber-500'}>
                                      {q.tests_passed}
                                    </span>
                                    <span className="text-zinc-400">/{q.tests_total}</span>
                                  </td>
                                  <td className="p-3 text-center text-zinc-500 dark:text-zinc-400">{Math.floor(q.time_taken / 60)}m {q.time_taken % 60}s</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>

                      {/* AI Copilot Evaluation Actions */}
                      <div className="pt-4 border-t border-gray-150 dark:border-zinc-900 space-y-4 text-left">
                        <div className="space-y-1">
                          <h4 className="font-bold text-zinc-800 dark:text-zinc-200 text-xs">AI Evaluation & Recruiter Assistance</h4>
                          <p className="text-[10px] text-zinc-450 dark:text-zinc-400">Generate targeted interview material and recruiter feedback reports based on this candidate's metrics.</p>
                        </div>

                        <div className="flex flex-wrap gap-3">
                          <button
                            onClick={() => handleGenerateQuestions(selectedExternalAssessment.assessment_id)}
                            disabled={generatingQuestions}
                            className="bg-zinc-900 hover:bg-zinc-800 dark:bg-white dark:hover:bg-zinc-100 text-white dark:text-zinc-950 px-4 py-2.5 rounded-xl font-bold text-xs cursor-pointer shadow transition-all flex items-center gap-1.5"
                          >
                            {generatingQuestions ? 'Generating Questions...' : 'Generate Interview Questions'}
                          </button>
                          <button
                            onClick={() => handleGenerateReport(selectedExternalAssessment.assessment_id)}
                            disabled={generatingReport}
                            className="bg-accent hover:bg-accent/90 text-white px-4 py-2.5 rounded-xl font-bold text-xs cursor-pointer shadow transition-all flex items-center gap-1.5"
                          >
                            {generatingReport ? 'Generating Report...' : 'Generate Evaluation Report'}
                          </button>
                        </div>
                      </div>

                      {/* Display AI Interview Questions */}
                      {selectedExternalAssessment.interview_questions && (
                        <div className="pt-4 border-t border-gray-150 dark:border-zinc-900 text-left space-y-3.5">
                          <h4 className="font-bold text-zinc-800 dark:text-zinc-200 text-xs flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded bg-primary/10 text-primary text-[9px] font-bold">GEMINI CO-PILOT</span>
                            Personalized Interview Questions (Tailored)
                          </h4>
                          <div className="space-y-3">
                            {selectedExternalAssessment.interview_questions.map((item: any, idx: number) => (
                              <div key={idx} className="p-4 rounded-xl border border-zinc-150 dark:border-zinc-900 bg-zinc-50/50 dark:bg-zinc-900/10 text-xs space-y-2 relative overflow-hidden">
                                <div className="absolute top-0 right-0 px-2 py-0.5 bg-zinc-150 dark:bg-zinc-900 text-[9px] text-zinc-400 dark:text-zinc-550 rounded-bl font-mono">
                                  {item.question_type}
                                </div>
                                <p className="font-bold text-zinc-900 dark:text-white pr-20">Q: {item.question_text}</p>
                                <div className="p-2.5 rounded-lg bg-amber-500/5 border border-amber-500/10 text-zinc-500 dark:text-zinc-400 text-[11px] leading-relaxed">
                                  <span className="font-bold text-amber-600 dark:text-amber-500">Why this question?</span> {item.why_this_question}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Display Evidence-based Recruiter Report */}
                      {selectedExternalAssessment.evaluation_report && (
                        <div className="pt-4 border-t border-gray-150 dark:border-zinc-900 text-left space-y-4">
                          <h4 className="font-bold text-zinc-800 dark:text-zinc-200 text-xs flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded bg-accent/10 text-accent text-[9px] font-bold">GEMINI CO-PILOT</span>
                            Evidence-Backed Evaluation Report
                          </h4>

                          <div className="grid grid-cols-2 gap-4 text-xs">
                            <div className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900/60 bg-zinc-50 dark:bg-zinc-900/30 space-y-1">
                              <span className="text-[10px] font-bold text-zinc-450 block uppercase tracking-wide">Overall Recommendation</span>
                              <span className="text-lg font-display font-extrabold text-accent">
                                {selectedExternalAssessment.evaluation_report.overall_recommendation}
                              </span>
                            </div>
                            
                            <div className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900/60 bg-zinc-50 dark:bg-zinc-900/30 space-y-2">
                              <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-wide block">Skill Ratings</span>
                              <div className="grid grid-cols-2 gap-2 text-[10px]">
                                <div>
                                  <span className="text-zinc-400">Technical: </span>
                                  <span className="font-bold">{selectedExternalAssessment.evaluation_report.ratings?.technical_strength}</span>
                                </div>
                                <div>
                                  <span className="text-zinc-400">Problem Solving: </span>
                                  <span className="font-bold">{selectedExternalAssessment.evaluation_report.ratings?.problem_solving}</span>
                                </div>
                                <div>
                                  <span className="text-zinc-400">SQL: </span>
                                  <span className="font-bold">{selectedExternalAssessment.evaluation_report.ratings?.sql}</span>
                                </div>
                                <div>
                                  <span className="text-zinc-400">Algorithms: </span>
                                  <span className="font-bold">{selectedExternalAssessment.evaluation_report.ratings?.algorithms}</span>
                                </div>
                              </div>
                            </div>
                          </div>

                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                            <div className="space-y-1.5">
                              <span className="font-bold text-zinc-400 block uppercase text-[10px]">Key Strengths</span>
                              <ul className="list-disc list-inside space-y-1 text-zinc-700 dark:text-zinc-300">
                                {selectedExternalAssessment.evaluation_report.strengths?.map((s: string, idx: number) => (
                                  <li key={idx}>{s}</li>
                                ))}
                              </ul>
                            </div>
                            <div className="space-y-1.5">
                              <span className="font-bold text-zinc-400 block uppercase text-[10px]">Areas for Validation</span>
                              <ul className="list-disc list-inside space-y-1 text-zinc-700 dark:text-zinc-300">
                                {selectedExternalAssessment.evaluation_report.areas_for_validation?.map((s: string, idx: number) => (
                                  <li key={idx}>{s}</li>
                                ))}
                              </ul>
                            </div>
                          </div>

                          <div className="space-y-1.5 text-xs">
                            <span className="font-bold text-zinc-400 block uppercase text-[10px]">Suggested Interview Focus</span>
                            <div className="flex flex-wrap gap-1.5">
                              {selectedExternalAssessment.evaluation_report.suggested_interview_focus?.map((f: string, idx: number) => (
                                <span key={idx} className="px-2.5 py-1 rounded-xl bg-zinc-100 dark:bg-zinc-900 border border-gray-200 dark:border-zinc-800 font-semibold">{f}</span>
                              ))}
                            </div>
                          </div>

                          {/* Traceable Evidence block */}
                          <div className="space-y-2 text-xs">
                            <span className="font-bold text-zinc-400 block uppercase text-[10px]">Traceable Evidence</span>
                            <div className="space-y-2">
                              {selectedExternalAssessment.evaluation_report.evidence_points?.map((item: any, idx: number) => (
                                <div key={idx} className="p-3 rounded-xl border border-gray-150 dark:border-zinc-900 bg-zinc-50/30 dark:bg-zinc-900/10 space-y-1">
                                  <p className="font-semibold text-zinc-800 dark:text-zinc-200">&bull; {item.point}</p>
                                  <div className="text-[10px] text-accent font-semibold bg-accent/5 border border-accent/10 px-2 py-0.5 rounded inline-block font-mono">
                                    Evidence: {item.evidence}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Interview Evidence & Rubric Analysis Section */}
                  <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-6">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-gray-100 dark:border-zinc-900">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-[9px] font-bold text-emerald-500 uppercase tracking-widest block">EVIDENCE SOURCE</span>
                          {candidateInterviews.length > 0 && (
                            <span className={`px-2 py-0.5 rounded-md text-[9px] font-bold uppercase tracking-wider ${
                              candidateInterviews[0].status === 'analyzed'
                                ? 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
                                : 'bg-amber-500/10 text-amber-500 border border-amber-500/20'
                            }`}>
                              {candidateInterviews[0].status === 'analyzed' ? 'Rubric Analyzed' : 'Analysis Pending'}
                            </span>
                          )}
                        </div>
                        <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2 mt-0.5">
                          <Mic className="w-4 h-4 text-emerald-500" />
                          Interview Evidence & Transcript Analysis
                        </h3>
                        <p className="text-xs text-zinc-400">
                          Verbal interview data analyzed against the campaign rubric.
                        </p>
                      </div>

                      <div className="flex items-center gap-2">
                        {candidateInterviews.length > 0 ? (
                          <>
                            {candidateInterviews[0].status !== 'analyzed' && (
                              <button
                                onClick={() => handleAnalyzeInterview(candidateInterviews[0].id)}
                                disabled={analyzingInterview || selectedCampaignDetail?.rubric_status !== 'approved'}
                                className="bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-bold px-3 py-2 rounded-xl flex items-center gap-1.5 shadow-sm transition-all cursor-pointer"
                              >
                                <Sparkles className="w-3.5 h-3.5" />
                                {analyzingInterview ? 'Analyzing Rubric...' : 'Analyze Against Rubric'}
                              </button>
                            )}
                            <button
                              onClick={() => handleDeleteInterview(candidateInterviews[0].id)}
                              className="text-red-500 hover:text-red-600 p-2 rounded-lg hover:bg-red-500/5 transition-colors cursor-pointer"
                              title="Delete Interview Record"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </>
                        ) : (
                          <button
                            onClick={() => setImportSourceTab('interview')}
                            className="bg-zinc-100 dark:bg-zinc-900 hover:bg-zinc-200 dark:hover:bg-zinc-800 text-zinc-800 dark:text-zinc-200 text-xs font-bold px-3 py-2 rounded-xl flex items-center gap-1.5 transition-all cursor-pointer border border-gray-200 dark:border-zinc-800"
                          >
                            <Plus className="w-3.5 h-3.5" /> Add Interview Transcript
                          </button>
                        )}
                      </div>
                    </div>

                    {interviewError && (
                      <div className="p-3 bg-red-500/5 border border-red-500/15 rounded-xl text-red-500 text-xs">
                        {interviewError}
                      </div>
                    )}

                    {candidateInterviews.length === 0 ? (
                      <div className="p-6 rounded-xl border border-dashed border-gray-200 dark:border-zinc-800 text-center space-y-2.5">
                        <Mic className="w-8 h-8 text-zinc-400 mx-auto" />
                        <p className="text-xs font-bold text-zinc-700 dark:text-zinc-300">No Interview Transcript Uploaded</p>
                        <p className="text-[11px] text-zinc-400 max-w-md mx-auto">
                          Verbal interview data is an optional evaluation source. Switch to the <strong>Interview Transcript</strong> tab on the right to paste transcript notes from screening or technical rounds.
                        </p>
                        <button
                          onClick={() => setImportSourceTab('interview')}
                          className="mt-2 text-xs font-bold text-primary hover:underline cursor-pointer"
                        >
                          Open Transcript Editor &rarr;
                        </button>
                      </div>
                    ) : (
                      <div className="space-y-6">
                        {/* Transcript snippet */}
                        <div className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900 bg-zinc-50 dark:bg-zinc-900/30 text-xs space-y-2">
                          <div className="flex justify-between items-center">
                            <span className="font-bold text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5 text-xs">
                              <FileText className="w-3.5 h-3.5 text-zinc-400" /> Transcript Preview
                            </span>
                            <span className="text-[10px] text-zinc-400 font-mono">
                              {candidateInterviews[0].transcript.length} characters
                            </span>
                          </div>
                          <p className="text-[11px] text-zinc-500 dark:text-zinc-400 font-mono whitespace-pre-wrap max-h-32 overflow-y-auto bg-white dark:bg-zinc-950 p-2.5 rounded-lg border border-gray-100 dark:border-zinc-900">
                            {candidateInterviews[0].transcript.slice(0, 500)}
                            {candidateInterviews[0].transcript.length > 500 && '...'}
                          </p>
                        </div>

                        {/* Interview Analysis Details (if analyzed) */}
                        {candidateInterviews[0].status === 'analyzed' && candidateInterviews[0].interview_analysis ? (
                          <div className="space-y-6 text-xs">
                            {/* Score Metrics */}
                            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-center">
                              <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900">
                                <span className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide block mb-0.5">Interview Score</span>
                                <span className="font-mono font-extrabold text-base text-emerald-500">
                                  {candidateInterviews[0].interview_analysis.interview_score ?? '--'}/100
                                </span>
                              </div>
                              <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900">
                                <span className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide block mb-0.5">Technical</span>
                                <span className="font-mono font-bold text-sm text-zinc-900 dark:text-white">
                                  {candidateInterviews[0].interview_analysis.technical_rating ?? '--'}/10
                                </span>
                              </div>
                              <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900">
                                <span className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide block mb-0.5">Problem Solving</span>
                                <span className="font-mono font-bold text-sm text-zinc-900 dark:text-white">
                                  {candidateInterviews[0].interview_analysis.problem_solving_rating ?? '--'}/10
                                </span>
                              </div>
                              <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900">
                                <span className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide block mb-0.5">Communication</span>
                                <span className="font-mono font-bold text-sm text-zinc-900 dark:text-white">
                                  {candidateInterviews[0].interview_analysis.communication_rating ?? '--'}/10
                                </span>
                              </div>
                              <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900 col-span-2 sm:col-span-1">
                                <span className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide block mb-0.5">Role Fit</span>
                                <span className="font-mono font-bold text-sm text-zinc-900 dark:text-white">
                                  {candidateInterviews[0].interview_analysis.role_fit_rating ?? '--'}/10
                                </span>
                              </div>
                            </div>

                            {/* AI Summary */}
                            <div className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900 bg-zinc-50 dark:bg-zinc-900/30 space-y-1.5">
                              <h4 className="font-bold text-zinc-800 dark:text-zinc-200 text-xs">AI Interview Assessment Summary</h4>
                              <p className="text-zinc-600 dark:text-zinc-400 leading-relaxed text-[11px]">
                                {candidateInterviews[0].interview_analysis.summary}
                              </p>
                            </div>

                            {/* Strengths and Areas to Improve */}
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                              <div className="space-y-2">
                                <h4 className="font-bold text-zinc-700 dark:text-zinc-300 uppercase tracking-wider text-[10px] flex items-center gap-1.5">
                                  <CheckCircle className="w-3.5 h-3.5 text-accent" /> Key Interview Strengths
                                </h4>
                                <ul className="list-disc list-inside space-y-1 text-zinc-600 dark:text-zinc-400 text-[11px]">
                                  {candidateInterviews[0].interview_analysis.strengths?.map((s: string, idx: number) => (
                                    <li key={idx}>{s}</li>
                                  ))}
                                </ul>
                              </div>

                              <div className="space-y-2">
                                <h4 className="font-bold text-zinc-700 dark:text-zinc-300 uppercase tracking-wider text-[10px] flex items-center gap-1.5">
                                  <AlertTriangle className="w-3.5 h-3.5 text-amber-500" /> Areas to Probe / Improve
                                </h4>
                                <ul className="list-disc list-inside space-y-1 text-zinc-600 dark:text-zinc-400 text-[11px]">
                                  {candidateInterviews[0].interview_analysis.areas_to_improve?.map((s: string, idx: number) => (
                                    <li key={idx}>{s}</li>
                                  ))}
                                </ul>
                              </div>
                            </div>

                            {/* Skills Demonstrated Badges */}
                            {candidateInterviews[0].interview_analysis.skills_demonstrated?.length > 0 && (
                              <div className="space-y-2">
                                <h4 className="font-bold text-zinc-700 dark:text-zinc-300 uppercase tracking-wider text-[10px]">
                                  Skills Demonstrated During Interview
                                </h4>
                                <div className="flex flex-wrap gap-1.5">
                                  {candidateInterviews[0].interview_analysis.skills_demonstrated.map((s: string, idx: number) => (
                                    <span
                                      key={idx}
                                      className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-500 text-[10px] font-bold"
                                    >
                                      <Check className="w-3 h-3" /> {s}
                                    </span>
                                  ))}
                                </div>
                              </div>
                            )}

                            {/* Traceable Evidence Table */}
                            {candidateInterviews[0].interview_analysis.evidence?.length > 0 && (
                              <div className="space-y-2.5">
                                <h4 className="font-bold text-zinc-800 dark:text-zinc-200 text-xs">
                                  Rubric-Aligned Evidence Points
                                </h4>
                                <div className="overflow-x-auto rounded-xl border border-gray-150 dark:border-zinc-900">
                                  <table className="w-full text-left border-collapse text-xs">
                                    <thead>
                                      <tr className="bg-zinc-50 dark:bg-zinc-900/50 text-[10px] font-bold uppercase tracking-wider text-zinc-400 border-b border-gray-150 dark:border-zinc-900">
                                        <th className="p-3 w-1/4">Competency</th>
                                        <th className="p-3 w-1/5 text-center">Status</th>
                                        <th className="p-3">Verifiable Observation / Quote</th>
                                      </tr>
                                    </thead>
                                    <tbody className="divide-y divide-gray-150 dark:divide-zinc-900 text-zinc-800 dark:text-zinc-200">
                                      {candidateInterviews[0].interview_analysis.evidence.map((ev: any, idx: number) => (
                                        <tr key={idx} className="hover:bg-zinc-50/50 dark:hover:bg-zinc-900/20">
                                          <td className="p-3 font-semibold text-zinc-900 dark:text-white">
                                            {ev.competency}
                                          </td>
                                          <td className="p-3 text-center">
                                            <span className={`inline-flex px-2 py-0.5 rounded-md text-[9px] font-bold uppercase tracking-wider ${
                                              ev.demonstrated === 'demonstrated'
                                                ? 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
                                                : ev.demonstrated === 'not_demonstrated'
                                                ? 'bg-red-500/10 text-red-500 border border-red-500/20'
                                                : 'bg-amber-500/10 text-amber-500 border border-amber-500/20'
                                            }`}>
                                              {ev.demonstrated?.replace('_', ' ')}
                                            </span>
                                          </td>
                                          <td className="p-3 text-[11px] leading-relaxed text-zinc-600 dark:text-zinc-300">
                                            <p>{ev.observation}</p>
                                            {ev.quote && (
                                              <p className="mt-1 text-[10px] italic text-zinc-400 border-l-2 border-primary/40 pl-2">
                                                "{ev.quote}"
                                              </p>
                                            )}
                                          </td>
                                        </tr>
                                      ))}
                                    </tbody>
                                  </table>
                                </div>
                              </div>
                            )}

                            {/* Suggested Follow-up Questions */}
                            {candidateInterviews[0].interview_analysis.follow_up_questions?.length > 0 && (
                              <div className="p-4 rounded-xl bg-primary/5 border border-primary/15 space-y-2">
                                <h4 className="font-bold text-primary text-xs flex items-center gap-1.5">
                                  <MessageSquare className="w-3.5 h-3.5" /> Suggested Follow-up Questions for Next Round
                                </h4>
                                <ul className="list-disc list-inside space-y-1 text-zinc-700 dark:text-zinc-300 text-[11px]">
                                  {candidateInterviews[0].interview_analysis.follow_up_questions.map((q: string, idx: number) => (
                                    <li key={idx}>{q}</li>
                                  ))}
                                </ul>
                              </div>
                            )}

                            {/* Re-analyze action */}
                            <div className="flex justify-end pt-2">
                              <button
                                onClick={() => handleAnalyzeInterview(candidateInterviews[0].id)}
                                disabled={analyzingInterview}
                                className="text-xs text-primary font-bold hover:underline cursor-pointer flex items-center gap-1"
                              >
                                <Sparkles className="w-3.5 h-3.5" /> Re-run Interview Analysis
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div className="p-4 rounded-xl bg-amber-500/5 border border-amber-500/20 space-y-2">
                            <p className="text-xs font-bold text-amber-600 dark:text-amber-400">
                              Transcript ready for AI evaluation
                            </p>
                            <p className="text-[11px] text-zinc-400">
                              Click "Analyze Against Rubric" to evaluate this verbal transcript against your approved campaign competencies.
                            </p>
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Recruiter-Only Evaluation View */}
                  {candidateEvaluation && (
                    <div
                      data-tour="evaluation-panel"
                      className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-6"
                    >
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-gray-100 dark:border-zinc-900">
                        <div>
                          <div className="flex items-center gap-2">
                            <h3 className="text-base font-display font-bold text-zinc-900 dark:text-white flex items-center gap-2">
                              <ShieldCheck className="w-5 h-5 text-red-500" /> Recruiter Evaluation Panel (Proprietary)
                            </h3>
                          </div>
                          <p className="text-xs text-zinc-400">This workspace is private and secured. Candidates cannot access these metrics.</p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          {/* Sources used pills */}
                          {(candidateEvaluation.sources_used?.length ? candidateEvaluation.sources_used : ['Assessment']).map((src: string) => (
                            <span key={src} className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-900 border border-gray-200 dark:border-zinc-800 text-[9px] font-bold text-zinc-700 dark:text-zinc-300">
                              {src}
                            </span>
                          ))}
                          <span className="px-2 py-0.5 rounded bg-zinc-100 dark:bg-zinc-900 text-zinc-400 border border-gray-200 dark:border-zinc-800 text-[9px] font-bold uppercase tracking-wider font-mono">
                            Rubric v{candidateEvaluation.rubric_version}
                          </span>
                        </div>
                      </div>

                      {/* Hard Threshold Violation Notice */}
                      {!candidateEvaluation.mandatory_requirements_met && (
                        <div className="p-3.5 bg-red-500/10 border border-red-500/25 rounded-xl text-red-500 text-xs flex items-center gap-3">
                          <AlertTriangle className="w-5 h-5 flex-shrink-0 text-red-500" />
                          <div className="space-y-0.5">
                            <span className="font-bold block">Mandatory Rubric Criteria Not Met</span>
                            <span className="text-[11px] text-red-400 leading-normal">
                              Candidate failed one or more hard rubric minimum thresholds. High verbal interview performance cannot override mandatory requirements.
                            </span>
                          </div>
                        </div>
                      )}

                      {/* AI recommendations header */}
                      <div className="grid grid-cols-3 gap-4 text-xs">
                        <div className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900/60 bg-zinc-50 dark:bg-zinc-900/30 space-y-1">
                          <span className="text-[10px] font-bold text-zinc-450 block uppercase tracking-wide">AI Recommendation</span>
                          <span className={`text-lg font-display font-extrabold ${
                            candidateEvaluation.recommendation?.toLowerCase().includes('hire') && !candidateEvaluation.recommendation?.toLowerCase().includes('no')
                              ? 'text-accent'
                              : 'text-red-500'
                          }`}>
                            {candidateEvaluation.recommendation}
                          </span>
                          <span className="text-[9px] text-zinc-400 block leading-tight pt-1 border-t border-gray-100 dark:border-zinc-800">
                            Note: Recruiters review and make final decision.
                          </span>
                        </div>
                        <div className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900/60 bg-zinc-50 dark:bg-zinc-900/30 space-y-1">
                          <span className="text-[10px] font-bold text-zinc-450 block uppercase tracking-wide">Confidence Score</span>
                          <span className="text-lg font-display font-extrabold text-zinc-900 dark:text-white">
                            {candidateEvaluation.confidence_score}%
                          </span>
                        </div>
                        <div className="p-4 rounded-xl border border-gray-150 dark:border-zinc-900/60 bg-zinc-50 dark:bg-zinc-900/30 space-y-1">
                          <span className="text-[10px] font-bold text-zinc-450 block uppercase tracking-wide">Rubric Match</span>
                          <span className="text-lg font-display font-extrabold text-primary">
                            {candidateEvaluation.match_percentage}%
                          </span>
                        </div>
                      </div>

                      {/* Rating details */}
                      <div className="grid grid-cols-3 gap-2 text-center text-xs">
                        <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900">
                          <span className="text-[9px] text-zinc-400 block mb-0.5">Technical Rating</span>
                          <span className="font-bold font-mono text-sm">{candidateEvaluation.technical_rating}/10</span>
                        </div>
                        <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900">
                          <span className="text-[9px] text-zinc-400 block mb-0.5">Problem Solving Rating</span>
                          <span className="font-bold font-mono text-sm">{candidateEvaluation.problem_solving_rating}/10</span>
                        </div>
                        <div className="p-3 bg-zinc-50 dark:bg-zinc-900/30 rounded-xl border border-gray-150 dark:border-zinc-900">
                          <span className="text-[9px] text-zinc-400 block mb-0.5">Communication Rating</span>
                          <span className="font-bold font-mono text-sm">{candidateEvaluation.communication_rating}/10</span>
                        </div>
                      </div>

                      {/* Recruiter reasoning */}
                      <div className="space-y-4 text-xs leading-relaxed">
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <h4 className="font-bold text-zinc-800 dark:text-zinc-200 mb-1.5">Recruiter strengths (Public)</h4>
                            <p className="bg-zinc-50 dark:bg-zinc-900/30 p-3.5 rounded-xl border border-gray-150 dark:border-zinc-900">{candidateEvaluation.strengths}</p>
                          </div>
                          <div>
                            <h4 className="font-bold text-zinc-800 dark:text-zinc-200 mb-1.5">Recruiter weaknesses (Public)</h4>
                            <p className="bg-zinc-50 dark:bg-zinc-900/30 p-3.5 rounded-xl border border-gray-150 dark:border-zinc-900">{candidateEvaluation.weaknesses}</p>
                          </div>
                        </div>

                        <div>
                          <h4 className="font-bold text-zinc-800 dark:text-zinc-200 mb-1">Recruiter-Only Detailed Reasoning (Confidential)</h4>
                          <p className="bg-zinc-50 dark:bg-zinc-900/30 p-3.5 rounded-xl border border-gray-150 dark:border-zinc-900">{candidateEvaluation.reasoning}</p>
                        </div>

                        {/* Multi-Source Synthesized Evidence Summary */}
                        {candidateEvaluation.evidence_summary?.length > 0 && (
                          <div className="space-y-2 pt-2 border-t border-gray-100 dark:border-zinc-900">
                            <h4 className="font-bold text-zinc-800 dark:text-zinc-200 text-xs flex items-center gap-2">
                              <Layers className="w-3.5 h-3.5 text-primary" /> Synthesized Multi-Source Evidence
                            </h4>
                            <div className="space-y-2">
                              {candidateEvaluation.evidence_summary.map((ev: any, idx: number) => (
                                <div key={idx} className="p-3 rounded-xl border border-gray-150 dark:border-zinc-900 bg-zinc-50/50 dark:bg-zinc-900/20 text-xs space-y-1">
                                  <div className="flex items-center justify-between">
                                    <span className="font-bold text-zinc-900 dark:text-white">{ev.competency || ev.point}</span>
                                    <span className="text-[9px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-primary/10 text-primary border border-primary/20">
                                      {ev.source || 'Evidence'}
                                    </span>
                                  </div>
                                  <p className="text-[11px] text-zinc-600 dark:text-zinc-400">{ev.observation || ev.evidence}</p>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        <div className="grid grid-cols-2 gap-4 pt-2 border-t border-gray-100 dark:border-zinc-900">
                          <div>
                            <h4 className="font-bold text-zinc-400 mb-1 text-[10px] uppercase">Matched Skills</h4>
                            <div className="flex flex-wrap gap-1.5">
                              {candidateEvaluation.matched_skills?.map((s: string) => (
                                <span key={s} className="px-2 py-0.5 rounded bg-accent/5 border border-accent/15 text-accent text-[9px] font-bold">{s}</span>
                              ))}
                            </div>
                          </div>
                          <div>
                            <h4 className="font-bold text-zinc-400 mb-1 text-[10px] uppercase">Missing Skills</h4>
                            <div className="flex flex-wrap gap-1.5">
                              {candidateEvaluation.missing_skills?.map((s: string) => (
                                <span key={s} className="px-2 py-0.5 rounded bg-red-500/5 border border-red-500/10 text-red-500 text-[9px] font-bold">{s}</span>
                              ))}
                            </div>
                          </div>
                        </div>

                        <div className="pt-2 border-t border-gray-100 dark:border-zinc-900 flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-zinc-800 dark:text-zinc-200">Mandatory Requirements Met:</span>
                            <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                              candidateEvaluation.mandatory_requirements_met
                                ? 'bg-accent/10 border-accent/20 text-accent'
                                : 'bg-red-500/10 border-red-500/20 text-red-500'
                            }`}>
                              {candidateEvaluation.mandatory_requirements_met ? 'MET' : 'NOT MET'}
                            </span>
                          </div>

                          {/* Share report button directly from evaluation */}
                          <button
                            data-tour={candidateAssessments.length === 0 ? 'share-feedback-btn' : undefined}
                            onClick={() => handleGenerateShareToken()}
                            disabled={generatingShareToken}
                            className="bg-accent hover:bg-accent/90 text-white text-[10px] font-bold px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer"
                          >
                            <Clipboard className="w-3.5 h-3.5" /> {generatingShareToken ? 'Generating...' : 'Get Candidate Share Link'}
                          </button>
                        </div>

                        {/* Share Token Link output */}
                        {shareTokenText && (
                          <div
                            data-tour={candidateAssessments.length === 0 ? 'share-link-box' : undefined}
                            className="flex gap-2 items-center bg-zinc-950 border border-zinc-900 p-2.5 rounded-xl select-all mt-2"
                          >
                            <input
                              type="text"
                              readOnly
                              value={shareTokenText}
                              className="w-full text-[10px] font-mono bg-transparent text-accent focus:outline-none border-none"
                            />
                            <button
                              onClick={() => {
                                navigator.clipboard.writeText(shareTokenText)
                                alert('Link copied to clipboard!')
                              }}
                              className="text-primary hover:underline font-bold text-[10px] flex-shrink-0 cursor-pointer"
                            >
                              Copy
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                </div>

                {/* Right: Mock Add Assessment Form or Import Assessment */}
                <div className="lg:col-span-4 space-y-4">
                  <div className="rounded-2xl border border-gray-200/60 dark:border-zinc-900 bg-white dark:bg-zinc-950 p-5 md:p-6 shadow-premium space-y-4 text-xs">
                    
                    {/* Tab selection */}
                    <div className="flex border-b border-gray-150 dark:border-zinc-900 pb-2 gap-3 overflow-x-auto">
                      <button
                        onClick={() => setImportSourceTab('manual')}
                        className={`font-display font-bold pb-1 text-xs cursor-pointer transition-all whitespace-nowrap ${
                          importSourceTab === 'manual'
                            ? 'text-primary border-b-2 border-primary'
                            : 'text-zinc-400 hover:text-zinc-650 dark:hover:text-zinc-200'
                        }`}
                      >
                        Manual Scores
                      </button>
                      <button
                        onClick={() => setImportSourceTab('import')}
                        className={`font-display font-bold pb-1 text-xs cursor-pointer transition-all whitespace-nowrap ${
                          importSourceTab === 'import'
                            ? 'text-primary border-b-2 border-primary'
                            : 'text-zinc-400 hover:text-zinc-650 dark:hover:text-zinc-200'
                        }`}
                      >
                        External Import
                      </button>
                      <button
                        onClick={() => setImportSourceTab('interview')}
                        className={`font-display font-bold pb-1 text-xs cursor-pointer transition-all whitespace-nowrap flex items-center gap-1 ${
                          importSourceTab === 'interview'
                            ? 'text-primary border-b-2 border-primary'
                            : 'text-zinc-400 hover:text-zinc-650 dark:hover:text-zinc-200'
                        }`}
                      >
                        <Mic className="w-3 h-3" /> Interview Transcript
                      </button>
                    </div>

                    {importSourceTab === 'manual' ? (
                      <div>
                        <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white mb-3 text-left">
                          Enter Assessment Marks
                        </h3>
                        <form onSubmit={handleSaveAssessment} className="space-y-3.5 text-xs text-left">
                          <div className="space-y-1">
                            <label className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide">Round Name</label>
                            <input
                              type="text"
                              required
                              value={newRound}
                              onChange={(e) => setNewRound(e.target.value)}
                              className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide">Coding Score (0-100)</label>
                            <input
                              type="number"
                              required
                              value={newScoreCoding}
                              onChange={(e) => setNewScoreCoding(Number(e.target.value))}
                              className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide">MCQ Score (0-100)</label>
                            <input
                              type="number"
                              required
                              value={newScoreMcq}
                              onChange={(e) => setNewScoreMcq(Number(e.target.value))}
                              className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide">Problem Solving (0-100)</label>
                            <input
                              type="number"
                              required
                              value={newScoreProblem}
                              onChange={(e) => setNewScoreProblem(Number(e.target.value))}
                              className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide">Communication (0-100)</label>
                            <input
                              type="number"
                              required
                              value={newScoreComm}
                              onChange={(e) => setNewScoreComm(Number(e.target.value))}
                              className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white focus:outline-none"
                            />
                          </div>

                          <button
                            type="submit"
                            disabled={savingAssessment}
                            className="w-full bg-primary hover:bg-primary-hover text-white text-xs font-bold py-2.5 rounded-xl transition-all cursor-pointer"
                          >
                            {savingAssessment ? 'Saving...' : 'Save Assessment Scores'}
                          </button>
                        </form>
                      </div>
                    ) : importSourceTab === 'import' ? (
                      <div>
                        <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white mb-1 text-left">
                          Import External Assessment
                        </h3>
                        <p className="text-[10px] text-zinc-400 mb-3 text-left font-semibold">Import a standardized JSON payload representing external platform assessment results.</p>
                        
                        <form onSubmit={handleImportExternalAssessment} className="space-y-3.5 text-left">
                          <div className="space-y-1.5">
                            <div className="flex justify-between items-center">
                              <label className="text-[9px] font-bold text-zinc-400 uppercase tracking-wide">Assessment JSON</label>
                              <button
                                type="button"
                                onClick={handleLoadSampleJson}
                                className="text-[10px] text-primary font-bold hover:underline cursor-pointer"
                              >
                                Load Sample HackerRank JSON
                              </button>
                            </div>
                            <textarea
                              required
                              rows={12}
                              placeholder='Pasted assessment results JSON...'
                              value={externalJsonText}
                              onChange={(e) => setExternalJsonText(e.target.value)}
                              className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white font-mono text-[10px] focus:outline-none resize-none"
                            />
                          </div>

                          <button
                            type="submit"
                            disabled={importingExternal}
                            className="w-full bg-primary hover:bg-primary-hover text-white text-xs font-bold py-2.5 rounded-xl transition-all cursor-pointer"
                          >
                            {importingExternal ? 'Importing & Analyzing...' : 'Import & Analyze Assessment'}
                          </button>
                        </form>
                      </div>
                    ) : (
                      <div>
                        <div className="flex justify-between items-center mb-1">
                          <h3 className="text-sm font-display font-bold text-zinc-900 dark:text-white text-left">
                            Interview Transcript
                          </h3>
                          <button
                            type="button"
                            onClick={handlePopulateSampleInterview}
                            className="text-[10px] text-primary font-bold hover:underline cursor-pointer"
                          >
                            Load Sample
                          </button>
                        </div>
                        <p className="text-[10px] text-zinc-400 mb-3 text-left font-semibold">
                          Paste conversation transcripts or notes. Evaluated against campaign rubric competencies.
                        </p>

                        <form onSubmit={handleSaveInterview} className="space-y-3 text-left">
                          <div className="space-y-1">
                            <div className="flex justify-between items-center text-[9px] text-zinc-400">
                              <label className="font-bold uppercase tracking-wide">Transcript Notes</label>
                              <span className={interviewTranscript.trim().length >= 10 && interviewTranscript.length <= 50000 ? 'text-zinc-400' : 'text-amber-500 font-bold'}>
                                {interviewTranscript.length.toLocaleString()} / 50,000 chars
                              </span>
                            </div>
                            <textarea
                              required
                              rows={14}
                              placeholder="Interviewer: Can you explain your experience with distributed systems?&#10;Candidate: Yes, in my previous role..."
                              value={interviewTranscript}
                              onChange={(e) => setInterviewTranscript(e.target.value)}
                              className="w-full px-3 py-2 rounded-lg border border-gray-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/50 text-zinc-900 dark:text-white font-mono text-[10px] focus:outline-none resize-none leading-relaxed"
                            />
                          </div>

                          {interviewError && (
                            <div className="p-2.5 bg-red-500/5 border border-red-500/15 rounded-lg text-red-500 text-[10px]">
                              {interviewError}
                            </div>
                          )}

                          <div className="flex flex-col gap-2 pt-1">
                            <button
                              type="submit"
                              disabled={savingInterview || interviewTranscript.trim().length < 10}
                              className="w-full bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-xs font-bold py-2.5 rounded-xl transition-all cursor-pointer shadow-sm"
                            >
                              {savingInterview ? 'Saving...' : candidateInterviews.length > 0 ? 'Update Interview Transcript' : 'Save Interview Transcript'}
                            </button>

                            {selectedCampaignDetail?.rubric_status === 'approved' && (
                              <button
                                type="button"
                                onClick={() => handleAnalyzeInterview()}
                                disabled={analyzingInterview || interviewTranscript.trim().length < 10}
                                className="w-full bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-bold py-2.5 rounded-xl transition-all cursor-pointer shadow-sm flex items-center justify-center gap-1.5"
                              >
                                <Sparkles className="w-3.5 h-3.5" />
                                {analyzingInterview ? 'Analyzing Against Rubric...' : 'Save & Analyze Against Rubric'}
                              </button>
                            )}
                          </div>
                        </form>
                      </div>
                    )}
                  </div>
                </div>

              </div>
            </div>
          ) : subView === 'security' ? (
            /* SECURITY & PRIVACY CENTER */
            <SecurityPrivacyView />
          ) : null}

        </div>
      </div>

      {/* Creation campaign modal */}
      <AnimatePresence>
        {isModalOpen && (
          <CreateCampaignModal
            isOpen={isModalOpen}
            onClose={() => setIsModalOpen(false)}
            onCreate={handleCreateCampaign}
          />
        )}
      </AnimatePresence>

      {/* Progressive, contextual onboarding walkthrough (one step at a time as user advances) */}
      <ProductTour
        isOpen={activeTourStepIndex !== null}
        step={activeTourStepIndex !== null ? tourSteps[activeTourStepIndex] : null}
        stepIndex={activeTourStepIndex ?? 0}
        totalSteps={tourSteps.length}
        onAcknowledge={handleTourAcknowledge}
        onSkip={handleTourSkip}
        darkMode={darkMode}
      />
    </div>
  )
}
