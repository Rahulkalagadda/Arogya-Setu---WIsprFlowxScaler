import { API_BASE_URL } from "./api";

export interface BloodBankItem {
  id: string;
  name: string;
  category: "Government" | "Red Cross / Charitable" | "Private";
  license_number?: string;
  state: string;
  district: string;
  subdistrict?: string;
  pincode?: string;
  address: string;
  contact_phone: string;
  nodal_officer?: string;
  email?: string;
  latitude?: number;
  longitude?: number;
  has_component_separation: boolean;
  is_24x7: boolean;
  distance_km?: number;
  requested_stock_units?: number;
  target_group?: string;
  target_component?: string;
  stocks?: Record<string, Record<string, number>>;
}

export interface CompatibilityInfo {
  blood_group: string;
  component_type: string;
  can_donate_to: string[];
  can_receive_from: string[];
  is_universal_donor: boolean;
  is_universal_recipient: boolean;
  clinical_guidance: string;
  important_rule: string;
}

export interface DonorEligibility {
  is_eligible: boolean;
  days_since_last_donation?: number | null;
  days_remaining: number;
  mandatory_deferral_days: number;
  next_eligible_date: string;
  weight_qualified: boolean;
  recommendation: string;
}

export interface BloodSOSRequest {
  id: string;
  patient_name: string;
  blood_group: string;
  component_type: string;
  units_needed: number;
  hospital_name: string;
  hospital_district: string;
  hospital_state: string;
  urgency_level: "STAT" | "URGENT" | "PLANNED";
  attendant_name: string;
  attendant_phone: string;
  clinical_reason?: string;
  status: "ACTIVE" | "FULFILLED" | "EXPIRED" | "CANCELLED";
  created_at: string;
  whatsapp_share_url?: string;
}

export interface DonationCamp {
  id: string;
  title: string;
  organizer: string;
  venue: string;
  district: string;
  state: string;
  camp_date: string;
  timings: string;
  contact_number: string;
}

// Fallback Mock Data in case backend is offline
const FALLBACK_BLOOD_BANKS: BloodBankItem[] = [
  {
    id: "bb_kem_mumbai",
    name: "KEM Hospital Blood Centre & Transfusion Medicine",
    category: "Government",
    license_number: "MH/B-108/2001",
    state: "Maharashtra",
    district: "Mumbai",
    subdistrict: "Parel",
    pincode: "400012",
    address: "Ground Floor, Multistorey Bldg, Acharya Donde Marg, Parel, Mumbai",
    contact_phone: "022-24107000",
    nodal_officer: "Dr. S. K. Pathak",
    has_component_separation: true,
    is_24x7: true,
    distance_km: 2.4,
    stocks: {
      PRBC: { "A+": 28, "A-": 4, "B+": 34, "B-": 6, "AB+": 12, "AB-": 2, "O+": 42, "O-": 8 },
      Platelets: { "A+": 14, "A-": 2, "B+": 18, "B-": 3, "AB+": 6, "AB-": 1, "O+": 22, "O-": 4 },
      "Whole Blood": { "A+": 10, "A-": 2, "B+": 15, "B-": 3, "AB+": 5, "AB-": 1, "O+": 18, "O-": 3 },
      FFP: { "A+": 20, "A-": 5, "B+": 25, "B-": 8, "AB+": 15, "AB-": 4, "O+": 30, "O-": 10 },
      Cryoprecipitate: { "A+": 8, "A-": 2, "B+": 10, "B-": 2, "AB+": 5, "AB-": 1, "O+": 12, "O-": 4 }
    }
  },
  {
    id: "bb_tata_memorial_mumbai",
    name: "Tata Memorial Centre Advanced Blood Centre",
    category: "Government",
    license_number: "MH/B-042/1998",
    state: "Maharashtra",
    district: "Mumbai",
    subdistrict: "Parel",
    pincode: "400012",
    address: "Dr. Ernest Borges Marg, Parel, Mumbai",
    contact_phone: "022-24177000",
    nodal_officer: "Dr. Ananya Ray",
    has_component_separation: true,
    is_24x7: true,
    distance_km: 3.1,
    stocks: {
      PRBC: { "A+": 20, "A-": 3, "B+": 24, "B-": 5, "AB+": 9, "AB-": 1, "O+": 31, "O-": 5 },
      Platelets: { "A+": 30, "A-": 5, "B+": 35, "B-": 8, "AB+": 14, "AB-": 3, "O+": 40, "O-": 9 },
      "Whole Blood": { "A+": 4, "A-": 1, "B+": 6, "B-": 1, "AB+": 2, "AB-": 0, "O+": 8, "O-": 2 },
      FFP: { "A+": 18, "A-": 4, "B+": 22, "B-": 6, "AB+": 12, "AB-": 3, "O+": 26, "O-": 8 },
      Cryoprecipitate: { "A+": 12, "A-": 4, "B+": 15, "B-": 4, "AB+": 8, "AB-": 2, "O+": 16, "O-": 5 }
    }
  },
  {
    id: "bb_redcross_mumbai",
    name: "Indian Red Cross Society National Blood Centre",
    category: "Red Cross / Charitable",
    license_number: "IRCS/MH-01/1975",
    state: "Maharashtra",
    district: "Mumbai",
    subdistrict: "Fort",
    pincode: "400001",
    address: "141, Shahid Bhagat Singh Road, Town Hall Compound, Fort, Mumbai",
    contact_phone: "022-22661524",
    nodal_officer: "Col. R. K. Joshi",
    has_component_separation: true,
    is_24x7: true,
    distance_km: 5.8,
    stocks: {
      PRBC: { "A+": 35, "A-": 6, "B+": 40, "B-": 8, "AB+": 16, "AB-": 3, "O+": 55, "O-": 12 },
      Platelets: { "A+": 10, "A-": 2, "B+": 12, "B-": 2, "AB+": 5, "AB-": 1, "O+": 15, "O-": 3 },
      "Whole Blood": { "A+": 25, "A-": 5, "B+": 30, "B-": 6, "AB+": 10, "AB-": 2, "O+": 35, "O-": 8 },
      FFP: { "A+": 25, "A-": 6, "B+": 28, "B-": 7, "AB+": 16, "AB-": 4, "O+": 32, "O-": 11 },
      Cryoprecipitate: { "A+": 6, "A-": 1, "B+": 8, "B-": 2, "AB+": 4, "AB-": 1, "O+": 10, "O-": 3 }
    }
  },
  {
    id: "bb_aiims_delhi",
    name: "AIIMS Main Blood Bank & Transfusion Centre",
    category: "Government",
    license_number: "DL/BB-001/1962",
    state: "Delhi",
    district: "South Delhi",
    subdistrict: "Ansari Nagar",
    pincode: "110029",
    address: "Ansari Nagar East, Ring Road, New Delhi",
    contact_phone: "011-26588500",
    nodal_officer: "Prof. D. K. Sharma",
    has_component_separation: true,
    is_24x7: true,
    distance_km: 1.2,
    stocks: {
      PRBC: { "A+": 45, "A-": 8, "B+": 50, "B-": 10, "AB+": 22, "AB-": 4, "O+": 68, "O-": 15 },
      Platelets: { "A+": 25, "A-": 4, "B+": 30, "B-": 5, "AB+": 12, "AB-": 2, "O+": 38, "O-": 8 },
      "Whole Blood": { "A+": 20, "A-": 3, "B+": 25, "B-": 4, "AB+": 8, "AB-": 2, "O+": 30, "O-": 6 },
      FFP: { "A+": 35, "A-": 8, "B+": 40, "B-": 10, "AB+": 20, "AB-": 5, "O+": 45, "O-": 12 },
      Cryoprecipitate: { "A+": 15, "A-": 3, "B+": 18, "B-": 4, "AB+": 10, "AB-": 2, "O+": 20, "O-": 5 }
    }
  }
];

export const bloodService = {
  async getBloodBanks(params?: {
    district?: string;
    state?: string;
    pincode?: string;
    blood_group?: string;
    component?: string;
    query?: string;
    lat?: number;
    lon?: number;
    radius_km?: number;
  }): Promise<BloodBankItem[]> {
    try {
      const q = new URLSearchParams();
      if (params?.district) q.append("district", params.district);
      if (params?.state) q.append("state", params.state);
      if (params?.pincode) q.append("pincode", params.pincode);
      if (params?.blood_group && params.blood_group !== "all") q.append("blood_group", params.blood_group);
      if (params?.component) q.append("component", params.component);
      if (params?.query) q.append("query", params.query);
      if (params?.lat !== undefined) q.append("lat", params.lat.toString());
      if (params?.lon !== undefined) q.append("lon", params.lon.toString());
      if (params?.radius_km !== undefined) q.append("radius_km", params.radius_km.toString());

      const res = await fetch(`${API_BASE_URL}/blood/banks?${q.toString()}`);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) return data;
      }
    } catch (e) {
      console.warn("Blood banks fetch failed, using fallback data:", e);
    }
    return FALLBACK_BLOOD_BANKS;
  },

  async getBloodCompatibility(bloodGroup: string = "O+", component: string = "prbc"): Promise<CompatibilityInfo> {
    try {
      const res = await fetch(`${API_BASE_URL}/blood/compatibility?blood_group=${encodeURIComponent(bloodGroup)}&component=${encodeURIComponent(component)}`);
      if (res.ok) {
        return await res.json();
      }
    } catch (e) {
      console.warn("Compatibility fetch failed:", e);
    }
    return {
      blood_group: bloodGroup,
      component_type: "PRBC",
      can_donate_to: ["O+", "A+", "B+", "AB+"],
      can_receive_from: ["O+", "O-"],
      is_universal_donor: false,
      is_universal_recipient: false,
      clinical_guidance: "Most prevalent blood type in India (~38% of population). Can receive O+ or O- red cells.",
      important_rule: "Mandatory: A major & minor cross-match test is clinically required prior to any patient transfusion."
    };
  },

  async getDonorEligibility(gender: string = "Male", lastDonationDate?: string, weightKg: number = 60): Promise<DonorEligibility> {
    try {
      const q = new URLSearchParams({ gender, weight_kg: weightKg.toString() });
      if (lastDonationDate) q.append("last_donation_date", lastDonationDate);
      const res = await fetch(`${API_BASE_URL}/blood/eligibility?${q.toString()}`);
      if (res.ok) {
        return await res.json();
      }
    } catch (e) {
      console.warn("Eligibility fetch failed:", e);
    }
    return {
      is_eligible: true,
      days_remaining: 0,
      mandatory_deferral_days: gender === "Male" ? 90 : 120,
      next_eligible_date: "Eligible Immediately",
      weight_qualified: true,
      recommendation: "Ready for voluntary whole blood or platelet donation."
    };
  },

  async getActiveSOS(district?: string): Promise<BloodSOSRequest[]> {
    try {
      const q = district ? `?district=${encodeURIComponent(district)}` : "";
      const res = await fetch(`${API_BASE_URL}/blood/sos${q}`);
      if (res.ok) {
        return await res.json();
      }
    } catch (e) {
      console.warn("SOS fetch failed:", e);
    }
    return [
      {
        id: "SOS-8F21B901",
        patient_name: "Pooja Verma",
        blood_group: "B+",
        component_type: "Platelets",
        units_needed: 2,
        hospital_name: "KEM Hospital, Parel",
        hospital_district: "Mumbai",
        hospital_state: "Maharashtra",
        urgency_level: "STAT",
        attendant_name: "Amit Verma (Brother)",
        attendant_phone: "+91 98201 44521",
        clinical_reason: "Dengue Thrombocytopenia (Platelets < 15,000)",
        status: "ACTIVE",
        created_at: new Date(Date.now() - 3600000).toISOString()
      },
      {
        id: "SOS-4C79E102",
        patient_name: "Sunil Gaikwad",
        blood_group: "O-",
        component_type: "PRBC",
        units_needed: 3,
        hospital_name: "Sion Hospital Trauma Ward",
        hospital_district: "Mumbai",
        hospital_state: "Maharashtra",
        urgency_level: "STAT",
        attendant_name: "Dr. Pradeep (Duty Medical Officer)",
        attendant_phone: "+91 98190 77312",
        clinical_reason: "Severe Polytrauma / Road Traffic Accident",
        status: "ACTIVE",
        created_at: new Date(Date.now() - 7200000).toISOString()
      }
    ];
  },

  async createSOS(payload: {
    patient_name: string;
    blood_group: string;
    component_type: string;
    units_needed: number;
    hospital_name: string;
    hospital_district: string;
    hospital_state: string;
    urgency_level: string;
    attendant_name: string;
    attendant_phone: string;
    clinical_reason?: string;
  }): Promise<BloodSOSRequest> {
    const res = await fetch(`${API_BASE_URL}/blood/sos`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error("Failed to broadcast Emergency SOS");
    return await res.json();
  },

  async fulfillSOS(sosId: string): Promise<boolean> {
    const res = await fetch(`${API_BASE_URL}/blood/sos/${sosId}/fulfill`, {
      method: "POST"
    });
    return res.ok;
  },

  async getCamps(district?: string): Promise<DonationCamp[]> {
    try {
      const q = district ? `?district=${encodeURIComponent(district)}` : "";
      const res = await fetch(`${API_BASE_URL}/blood/camps${q}`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn("Camps fetch failed:", e);
    }
    return [
      {
        id: "CAMP-MC01",
        title: "Red Cross Mega Blood Donation Drive",
        organizer: "Indian Red Cross Society & Rotary Club Mumbai",
        venue: "Chhatrapati Shivaji Maharaj Terminus (CSMT) Hall, Fort, Mumbai",
        district: "Mumbai",
        state: "Maharashtra",
        camp_date: "20 Nov 2026",
        timings: "09:00 AM - 06:00 PM",
        contact_number: "022-22661524"
      },
      {
        id: "CAMP-MC02",
        title: "National Thalassemia Support Donation Drive",
        organizer: "Think Foundation & KEM Transfusion Wing",
        venue: "KEM Hospital Campus, Parel, Mumbai",
        district: "Mumbai",
        state: "Maharashtra",
        camp_date: "22 Nov 2026",
        timings: "10:00 AM - 04:30 PM",
        contact_number: "022-24107000"
      }
    ];
  },

  async registerDonor(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    const res = await fetch(`${API_BASE_URL}/blood/donors`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error("Failed to register donor");
    return (await res.json()) as Record<string, unknown>;
  },

  async getBloodStats(): Promise<{
    verified_blood_banks: number;
    active_emergency_sos: number;
    upcoming_donation_camps: number;
    registered_volunteer_donors: number;
    emergency_helpline: string;
    national_transfusion_helpline: string;
  }> {
    try {
      const res = await fetch(`${API_BASE_URL}/blood/stats`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn("Blood stats fetch failed, using fallback:", e);
    }
    return {
      verified_blood_banks: 10,
      active_emergency_sos: 2,
      upcoming_donation_camps: 3,
      registered_volunteer_donors: 3,
      emergency_helpline: "104",
      national_transfusion_helpline: "1910"
    };
  }
};
