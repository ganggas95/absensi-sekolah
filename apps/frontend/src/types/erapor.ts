import type { AcademicYear } from "./management";

export type Semester = "GANJIL" | "GENAP";
export type ReportStatus = "DRAFT" | "FINAL";
export type GradingMode = "K13" | "MERDEKA" | "KKM";
export type PersonalityRating =
  | "Sangat Baik"
  | "Baik"
  | "Cukup"
  | "Kurang";
export type PaperSize = "A4" | "F4" | "CUSTOM";
export type PaperMargin = "NORMAL" | "NARROW" | "MODERATE";

export type ReportPaperSettings = {
  size: PaperSize;
  margin: PaperMargin;
  custom_width_mm: number;
  custom_height_mm: number;
  page_width_mm: number;
  page_height_mm: number;
  margins_mm: { top: number; right: number; bottom: number; left: number };
  content_width_mm: number;
};

export type ReportPaperSettingsInput = {
  size: PaperSize;
  margin: PaperMargin;
  custom_width_mm: number;
  custom_height_mm: number;
};

export type ERaporRombelOption = {
  id: string;
  name: string;
  class_level: string | null;
  academic_year_id: string | null;
  is_homeroom: boolean;
};

export type PredicateThreshold = {
  min: number;
  label: string;
};

export type PredicateIntervalRule = {
  type: string;
  rounding: string;
};

export type PredicateRule = {
  type: string;
  a_offset: number;
  b_offset: number;
  c_offset: number;
  fallback: PredicateThreshold[];
  interval_rule?: PredicateIntervalRule | null;
};

export type ERaporContext = {
  role: "ADMIN" | "GURU";
  teacher_id: string | null;
  is_homeroom_teacher: boolean;
  is_subject_teacher: boolean;
  subject_names: string[];
  grading_mode: GradingMode;
  predicate_rule: PredicateRule;
  academic_years: AcademicYear[];
  rombels: ERaporRombelOption[];
};

export type ReportCardSubject = {
  subject_id: string;
  subject_name: string;
  category: string;
  sort_order: number;
  kkm: number | null;
  interval_length: number | null;
  knowledge_score: number | null;
  skills_score: number | null;
  final_score: number | null;
  predicate: string | null;
  description: string | null;
};

export type ReportCard = {
  id: string;
  academic_year_id: string;
  semester: Semester;
  student_id: string;
  rombel_id: string;
  student_name: string;
  nis: string | null;
  nisn: string | null;
  class_level: string | null;
  rombel_name: string;
  parent_name: string | null;
  homeroom_teacher_name: string | null;
  homeroom_teacher_nip: string | null;
  headmaster_name: string | null;
  headmaster_nip: string | null;
  report_place: string | null;
  grading_mode: GradingMode;
  report_date: string | null;
  status: ReportStatus;
  homeroom_notes: string | null;
  sick_days: number;
  permission_days: number;
  absent_days: number;
  behavior_score: string | null;
  diligence_score: string | null;
  neatness_score: string | null;
  subjects: ReportCardSubject[];
  extracurriculars: Extracurricular[];
  subject_count: number;
  total_score: number | null;
  average_score: number | null;
  class_rank: number | null;
  class_size: number | null;
  class_rank_override: string | null;
  updated_at: string | null;
};

export type Extracurricular = {
  id?: string;
  extracurricular_id: string | null;
  name: string;
  score: string | null;
  description: string | null;
  sort_order: number;
  from_teacher?: boolean;
};

export type MasterExtracurricular = {
  id: string;
  academic_year_id: string;
  name: string;
  sort_order: number;
  is_active: boolean;
};

export type ReportCardSummary = {
  card_id: string;
  student_id: string;
  student_name: string;
  nisn: string | null;
  rombel_name: string;
  status: ReportStatus;
  average_score: number | null;
  subject_count: number;
  updated_at: string | null;
};

export type SubjectInputProgress = {
  completed: number;
  total: number;
  percentage: number | null;
  missing_subjects: string[];
};

export type RaporRosterStudent = {
  student_id: string;
  student_name: string;
  nisn: string | null;
  card: ReportCardSummary | null;
  progress: SubjectInputProgress;
};

export type RaporRoster = {
  items: RaporRosterStudent[];
  total: number;
};

export type BulkFinalizeFailure = {
  student_id: string;
  student_name: string;
  reason: string;
};

export type BulkFinalizeResult = {
  finalized_count: number;
  already_final_count: number;
  failures: BulkFinalizeFailure[];
  message: string;
};

export type SubjectOption = {
  id: string;
  code: string;
  name: string;
  category: string;
  sort_order: number;
  default_kkm: number | null;
  default_interval_length: number | null;
  is_active: boolean;
  in_schedule: boolean;
  has_grades: boolean;
};

export type ERaporGradeContext = {
  academic_year_id: string;
  academic_year_name: string;
  semester: Semester;
  rombel_id: string;
  rombel_name: string;
  subject_id: string;
  subject_name: string;
  graded_students: number;
  last_updated_at: string | null;
};

export type ERaporGradeContexts = {
  items: ERaporGradeContext[];
};

export type GradeMatrixStudent = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  card_id: string | null;
  status: ReportStatus | null;
  knowledge_score: number | null;
  skills_score: number | null;
  final_score: number | null;
  predicate: string | null;
  description: string | null;
  missing_sources: string[];
  grade_breakdown: GradeBreakdown | null;
};

export type GradeMatrix = {
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  subject_id: string;
  subject_name: string;
  kkm: number | null;
  interval_length: number | null;
  formula_active: boolean;
  scheme_version: number | null;
  students: GradeMatrixStudent[];
};

export type GradeBreakdown = {
  version: number;
  weights: Record<string, number>;
  normalized_weights: Record<string, number>;
  daily: { knowledge: number | null; skills: number | null; knowledge_count: number; skills_count: number };
  mid: { knowledge: number | null; skills: number | null };
  exam: { knowledge: number | null; skills: number | null };
  attendance: { score: number | null; recorded_sessions: number; counts: Record<string, number> };
  knowledge: number | null;
  skills: number | null;
  academic: number | null;
  final: number | null;
  missing: string[];
  complete: boolean;
};

export type AcademicTerm = {
  id: string;
  academic_year_id: string;
  academic_year_name: string;
  semester: Semester;
  start_date: string;
  end_date: string;
  active_scheme_version: number | null;
  active_scheme_id: string | null;
};

export type AssessmentScheme = {
  id: string;
  term_id: string;
  version: number;
  is_active: boolean;
  include_daily: boolean;
  daily_weight: number;
  include_mid: boolean;
  mid_weight: number;
  include_exam: boolean;
  exam_weight: number;
  include_attendance: boolean;
  attendance_weight: number;
  good_threshold: number;
  attention_threshold: number;
  alpha_threshold: number;
  late_threshold: number;
  truancy_threshold: number;
  created_by_name: string | null;
  created_at: string;
};

export type AssessmentSchemeList = {
  term: AcademicTerm;
  active: AssessmentScheme | null;
  versions: AssessmentScheme[];
};

export type AssessmentSchemePreview = {
  term_id: string;
  normalized_weights: Record<string, number>;
  draft_card_count: number;
  final_card_count: number;
  subjects_evaluated: number;
  subjects_changed: number;
  subjects_incomplete: number;
  warnings: string[];
};

export type ExamComponent = "MID_SEMESTER" | "SEMESTER";

export type ExamGradeStudent = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  card_status: ReportStatus | null;
  grade_locked: boolean;
  knowledge_score: number | null;
  skills_score: number | null;
};

export type ExamGradeMatrix = {
  term_id: string;
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  subject_id: string;
  subject_name: string;
  component: ExamComponent;
  can_edit: boolean;
  students: ExamGradeStudent[];
};

export type UASSummaryRow = {
  rombel_id: string;
  rombel_name: string;
  subject_id: string;
  subject_name: string;
  student_count: number;
  entered_count: number;
  completion_percentage: number;
  average_knowledge: number | null;
  average_skills: number | null;
  kkm: number;
  below_kkm_count: number;
};

export type StudentAchievementRow = {
  student_id: string;
  student_name: string;
  rombel_id: string;
  rombel_name: string;
  average_knowledge: number | null;
  average_skills: number | null;
  assessed_subjects: number;
  incomplete_subjects: number;
  is_good: boolean;
  needs_improvement: boolean;
};

export type StudentAttendanceRiskRow = {
  student_id: string;
  student_name: string;
  rombel_id: string;
  rombel_name: string;
  alpha_days: number;
  late_sessions: number;
  truancy_days: number;
  recorded_sessions: number;
  needs_attention: boolean;
};

export type AcademicDashboard = {
  term: AcademicTerm;
  rombel_id: string | null;
  subject_id: string | null;
  good_threshold: number;
  attention_threshold: number;
  alpha_threshold: number;
  late_threshold: number;
  truancy_threshold: number;
  formula_active: boolean;
  uas_summary: UASSummaryRow[];
  students: StudentAchievementRow[];
  attendance: StudentAttendanceRiskRow[];
};

export type ERaporProfile = {
  school_name: string;
  school_short_name: string | null;
  school_logo_url: string | null;
  school_address: string | null;
  school_city: string | null;
  school_npsn: string | null;
  grading_mode: GradingMode;
  predicates: { min: number; label: string }[];
  predicate_rule?: PredicateRule;
  batch_limit: number;
  current_headmaster_name: string | null;
  school_report_place: string | null;
  paper: ReportPaperSettings;
};

export type ERaporSettings = {
  academic_year_id: string;
  academic_year_name: string;
  grading_mode: GradingMode;
  paper: ReportPaperSettings;
  draft_card_count: number;
  is_configured: boolean;
  updated_at: string | null;
  updated_by_name: string | null;
};

export type ERaporSettingsInput = {
  grading_mode: GradingMode;
  paper: ReportPaperSettingsInput;
};

export type ERaporSettingsPreview = {
  draft_card_count: number;
  final_card_count: number;
  draft_cards_missing_kkm: number;
  draft_cards_missing_final: number;
  draft_cards_missing_components: number;
  warnings: string[];
};

export type ERaporSettingsAudit = {
  id: string;
  actor_name: string | null;
  action: string;
  old_values: {
    grading_mode?: string;
    paper?: { size?: string; width_mm?: number; height_mm?: number; margin?: string };
  } | null;
  new_values: {
    grading_mode?: string;
    paper?: { size?: string; width_mm?: number; height_mm?: number; margin?: string };
  } | null;
  affected_draft_cards: number;
  created_at: string;
};

export type ERaporOverview = {
  students: number;
  cards: number;
  finalized: number;
  draft: number;
  subjects_with_grades: number;
  expected_subjects: number;
  last_updated: string | null;
};

export type ERaporHomeroomRombel = {
  id: string;
  name: string;
  class_level: string | null;
  academic_year_id: string;
};

export type ERaporHomeroomContext = {
  academic_years: AcademicYear[];
  rombels: ERaporHomeroomRombel[];
};

export type ERaporHomeroomStudent = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  card_id: string | null;
  status: ReportStatus | null;
  rombel_conflict: boolean;
  sick_days: number;
  permission_days: number;
  absent_days: number;
  behavior_score: string | null;
  diligence_score: string | null;
  neatness_score: string | null;
  homeroom_notes: string | null;
  updated_at: string | null;
};

export type ERaporHomeroomUpdate = {
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  sick_days: number;
  permission_days: number;
  absent_days: number;
  behavior_score: string | null;
  diligence_score: string | null;
  neatness_score: string | null;
  homeroom_notes: string | null;
};
