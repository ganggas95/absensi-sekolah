import type {AttendanceStatus} from "./attendance";
import type {Semester} from "./erapor";

export type ExtracurricularAdvisor = {
  teacher_id: string;
  full_name: string;
  username: string;
  nip: string | null;
  role: "GURU" | "GURU_EKSKUL";
  is_active: boolean;
};

export type ExtracurricularParticipant = {
  student_id: string;
  full_name: string;
  nis: string | null;
  nisn: string | null;
  rombel_name: string | null;
  is_active: boolean;
};

export type ExtracurricularStudentCandidate = {
  student_id: string;
  full_name: string;
  nis: string | null;
  nisn: string | null;
  rombel_id: string | null;
  rombel_name: string | null;
};

export type ExtracurricularSchedule = {
  id: string;
  extracurricular_id: string;
  extracurricular_name: string;
  academic_year_id: string;
  academic_year_name: string;
  day_of_week: number;
  start_time: string;
  end_time: string;
  location: string | null;
  is_active: boolean;
};

export type ExtracurricularWorkspaceItem = {
  id: string;
  name: string;
  academic_year_id: string;
  academic_year_name: string;
  academic_year_active: boolean;
  is_active: boolean;
  participant_count: number;
  active_participant_count: number;
  schedule_count: number;
  can_manage: boolean;
};

export type ExtracurricularMeetingSummary = {
  id: string;
  extracurricular_id: string;
  schedule_id: string | null;
  meeting_date: string;
  start_time: string;
  end_time: string;
  total_students: number;
  recorded_students: number;
};

export type ExtracurricularAttendanceRow = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  rombel_name: string | null;
  status: AttendanceStatus | null;
  note: string | null;
  recorded_at: string | null;
};

export type ExtracurricularMeeting = ExtracurricularMeetingSummary & {
  attendance: ExtracurricularAttendanceRow[];
};

export type ExtracurricularGradeRow = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  rombel_name: string | null;
  is_active: boolean;
  score: string | null;
  description: string | null;
  locked: boolean;
};

export type ExtracurricularGrades = {
  extracurricular_id: string;
  semester: Semester;
  items: ExtracurricularGradeRow[];
};

export type ExtracurricularGradeSuggestion = {
  extracurricular_id: string;
  name: string;
  score: string | null;
  description: string | null;
};
