export type SchoolHeadmaster = {
  id: string;
  name: string;
  nip: string | null;
  start_date: string;
  end_date: string | null;
};

export type SchoolCurrentHeadmaster = {
  name: string;
  nip: string | null;
  start_date: string;
};

export type SchoolProfile = {
  id: number;
  name: string;
  short_name: string | null;
  foundation_name: string | null;
  accreditation_status: string | null;
  accreditation_number: string | null;
  website: string | null;
  email: string | null;
  phone: string | null;
  report_place: string | null;
  address: string | null;
  city: string | null;
  npsn: string | null;
  vision: string | null;
  mission: string | null;
  logo_url: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  headmasters: SchoolHeadmaster[];
  current_headmaster: SchoolHeadmaster | null;
};

export type SchoolPublicProfile = {
  name: string;
  short_name: string | null;
  address: string | null;
  city: string | null;
  npsn: string | null;
  logo_url: string | null;
  vision: string | null;
  mission: string | null;
  current_headmaster: SchoolCurrentHeadmaster | null;
};
