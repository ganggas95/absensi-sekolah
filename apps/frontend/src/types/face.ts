import type { DailyAttendance } from "./attendance";

export type FaceTemplate = {
  id: string;
  student_id: string;
  model_name: string;
  source: "ADMIN_UPLOAD" | "PHOTO_IMPORT" | string;
  quality?: Record<string, unknown> | null;
  created_at: string;
  created_by_name?: string | null;
};

export type FaceTemplateList = {
  student_id: string;
  count: number;
  max_templates: number;
  items: FaceTemplate[];
};

export type FaceEnrollResult = {
  filename: string;
  stored: boolean;
  face_id?: string | null;
  code?: string | null;
  message?: string | null;
};

export type FaceEnrollResponse = {
  student_id: string;
  enrolled_count: number;
  template_count: number;
  max_templates: number;
  results: FaceEnrollResult[];
};

export type FaceVerifyReason =
  | "MATCHED"
  | "NO_MATCH"
  | "AMBIGUOUS"
  | "NO_ENROLLED_FACES";

export type FaceVerifyStudent = {
  id: string;
  full_name: string;
  nisn?: string | null;
  rombel_name?: string | null;
};

export type FaceVerifyResponse = {
  matched: boolean;
  reason: FaceVerifyReason;
  message: string;
  similarity?: number | null;
  student?: FaceVerifyStudent | null;
  attendance?: DailyAttendance | null;
  already_recorded: boolean;
};

export type BulkFaceStatus =
  | "MATCHED"
  | "AMBIGUOUS"
  | "NO_MATCH"
  | "LOW_QUALITY"
  | "DUPLICATE";

export type BulkFaceItem = {
  index: number;
  bbox?: number[] | null;
  quality?: Record<string, unknown> | null;
  status: BulkFaceStatus;
  reason: string;
  message: string;
  similarity?: number | null;
  student?: FaceVerifyStudent | null;
  already_recorded: boolean;
};

export type BulkFaceVerifyResponse = {
  faces: BulkFaceItem[];
  matched_count: number;
  unknown_count: number;
  message: string;
  width?: number | null;
  height?: number | null;
  processing_ms?: number;
};

export type BulkFaceRecordedItem = {
  student_id: string;
  full_name: string;
  already_recorded: boolean;
  attendance?: DailyAttendance | null;
};

export type BulkFaceRecordResponse = {
  recorded: BulkFaceRecordedItem[];
  recorded_count: number;
  already_count: number;
  message: string;
};

export type FaceTestCandidate = {
  student: FaceVerifyStudent;
  similarity: number;
};

export type FaceTestFace = {
  index: number;
  bbox?: number[] | null;
  quality?: Record<string, unknown> | null;
  status: "MATCHED" | "AMBIGUOUS" | "NO_MATCH" | "LOW_QUALITY";
  reason: string;
  message: string;
  similarity?: number | null;
  student?: FaceVerifyStudent | null;
  candidates: FaceTestCandidate[];
};

export type FacePreviewResponse = {
  primary: FaceTestFace | null;
  faces: FaceTestFace[];
  threshold: number;
  margin: number;
  model_name: string;
  engine: string;
  width?: number | null;
  height?: number | null;
  processing_ms: number;
  message?: string | null;
};

export type FaceTestResponse = {
  faces: FaceTestFace[];
  count: number;
  matched_count: number;
  candidates_count: number;
  threshold: number;
  margin: number;
  model_name: string;
  engine: string;
  width?: number | null;
  height?: number | null;
};
