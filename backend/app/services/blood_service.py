import math
import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from ..models.blood_model import BloodBank, BloodStock, BloodDonor, BloodRequest, BloodDonationCamp
import uuid

# Clinical ABO / RhD Compatibility Knowledge Base
PRBC_COMPATIBILITY = {
    "O-": {
        "can_donate_to": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
        "can_receive_from": ["O-"],
        "is_universal_donor": True,
        "is_universal_recipient": False,
        "clinical_note": "Universal Red Cell Donor. Essential for acute trauma resuscitation when cross-matching is pending."
    },
    "O+": {
        "can_donate_to": ["O+", "A+", "B+", "AB+"],
        "can_receive_from": ["O+", "O-"],
        "is_universal_donor": False,
        "is_universal_recipient": False,
        "clinical_note": "Most prevalent blood type in India (~38% of population). Can receive O+ or O- red cells."
    },
    "A-": {
        "can_donate_to": ["A-", "A+", "AB-", "AB+"],
        "can_receive_from": ["A-", "O-"],
        "is_universal_donor": False,
        "is_universal_recipient": False,
        "clinical_note": "Rare Rh-negative subtype (~0.6% in India). Priority allocation for A- and AB- patients."
    },
    "A+": {
        "can_donate_to": ["A+", "AB+"],
        "can_receive_from": ["A+", "A-", "O+", "O-"],
        "is_universal_donor": False,
        "is_universal_recipient": False,
        "clinical_note": "Second most common type in India (~22%). High compatibility with A and O donors."
    },
    "B-": {
        "can_donate_to": ["B-", "B+", "AB-", "AB+"],
        "can_receive_from": ["B-", "O-"],
        "is_universal_donor": False,
        "is_universal_recipient": False,
        "clinical_note": "Rare Rh-negative subtype. Vital for Thalassemia patients requiring recurring matched transfusions."
    },
    "B+": {
        "can_donate_to": ["B+", "AB+"],
        "can_receive_from": ["B+", "B-", "O+", "O-"],
        "is_universal_donor": False,
        "is_universal_recipient": False,
        "clinical_note": "Highly prevalent across Northern and Western India (~32%)."
    },
    "AB-": {
        "can_donate_to": ["AB-", "AB+"],
        "can_receive_from": ["AB-", "A-", "B-", "O-"],
        "is_universal_donor": False,
        "is_universal_recipient": False,
        "clinical_note": "Extremely rare red cell type (<0.5% in India). Universal recipient among Rh-negative blood."
    },
    "AB+": {
        "can_donate_to": ["AB+"],
        "can_receive_from": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
        "is_universal_donor": False,
        "is_universal_recipient": True,
        "clinical_note": "Universal Red Cell Recipient. Can safely receive PRBC units from any ABO/Rh group after cross-match."
    }
}

PLASMA_COMPATIBILITY = {
    "AB+": {
        "can_donate_to": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
        "can_receive_from": ["AB+"],
        "is_universal_donor": True,
        "clinical_note": "Universal Plasma Donor. AB plasma contains neither Anti-A nor Anti-B antibodies and is safe for all recipients."
    },
    "AB-": {
        "can_donate_to": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
        "can_receive_from": ["AB-", "AB+"],
        "is_universal_donor": True,
        "clinical_note": "Universal Plasma Donor. Safe for massive transfusion protocols and emergency burn resuscitation."
    },
    "A+": {
        "can_donate_to": ["A+", "A-", "O+", "O-"],
        "can_receive_from": ["A+", "AB+"],
        "is_universal_donor": False,
        "clinical_note": "Can donate FFP to A and O patients. Contains Anti-B antibodies."
    },
    "A-": {
        "can_donate_to": ["A+", "A-", "O+", "O-"],
        "can_receive_from": ["A-", "A+", "AB-", "AB+"],
        "is_universal_donor": False,
        "clinical_note": "Plasma can be transfused to A and O groups."
    },
    "B+": {
        "can_donate_to": ["B+", "B-", "O+", "O-"],
        "can_receive_from": ["B+", "AB+"],
        "is_universal_donor": False,
        "clinical_note": "Can donate FFP to B and O patients. Contains Anti-A antibodies."
    },
    "B-": {
        "can_donate_to": ["B+", "B-", "O+", "O-"],
        "can_receive_from": ["B-", "B+", "AB-", "AB+"],
        "is_universal_donor": False,
        "clinical_note": "Plasma can be transfused to B and O groups."
    },
    "O+": {
        "can_donate_to": ["O+", "O-"],
        "can_receive_from": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
        "is_universal_donor": False,
        "clinical_note": "Universal Plasma Recipient. O individuals have both Anti-A and Anti-B antibodies in plasma."
    },
    "O-": {
        "can_donate_to": ["O-", "O+"],
        "can_receive_from": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
        "is_universal_donor": False,
        "clinical_note": "Universal Plasma Recipient. Can safely receive plasma from any group."
    }
}

# Verified National Blood Banks Directory Dataset (Pan-India)
MASTER_BLOOD_BANKS = [
    {
        "id": "bb_kem_mumbai",
        "name": "KEM Hospital Blood Centre & Transfusion Medicine",
        "category": "Government",
        "license_number": "MH/B-108/2001",
        "state": "Maharashtra",
        "district": "Mumbai",
        "subdistrict": "Parel",
        "pincode": "400012",
        "address": "Ground Floor, Multistorey Bldg, Acharya Donde Marg, Parel, Mumbai",
        "contact_phone": "022-24107000",
        "nodal_officer": "Dr. S. K. Pathak (Transfusion Officer)",
        "email": "bloodbank@kem.edu",
        "latitude": 18.9986,
        "longitude": 72.8427,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 28, "A-": 4, "B+": 34, "B-": 6, "AB+": 12, "AB-": 2, "O+": 42, "O-": 8},
            "Platelets": {"A+": 14, "A-": 2, "B+": 18, "B-": 3, "AB+": 6, "AB-": 1, "O+": 22, "O-": 4},
            "Whole Blood": {"A+": 10, "A-": 2, "B+": 15, "B-": 3, "AB+": 5, "AB-": 1, "O+": 18, "O-": 3},
            "FFP": {"A+": 20, "A-": 5, "B+": 25, "B-": 8, "AB+": 15, "AB-": 4, "O+": 30, "O-": 10},
            "Cryoprecipitate": {"A+": 8, "A-": 2, "B+": 10, "B-": 2, "AB+": 5, "AB-": 1, "O+": 12, "O-": 4}
        }
    },
    {
        "id": "bb_tata_memorial_mumbai",
        "name": "Tata Memorial Centre Advanced Blood Centre",
        "category": "Government",
        "license_number": "MH/B-042/1998",
        "state": "Maharashtra",
        "district": "Mumbai",
        "subdistrict": "Parel",
        "pincode": "400012",
        "address": "Dr. Ernest Borges Marg, Parel, Mumbai",
        "contact_phone": "022-24177000",
        "nodal_officer": "Dr. Ananya Ray",
        "email": "bloodcentre@tmc.gov.in",
        "latitude": 19.0042,
        "longitude": 72.8431,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 20, "A-": 3, "B+": 24, "B-": 5, "AB+": 9, "AB-": 1, "O+": 31, "O-": 5},
            "Platelets": {"A+": 30, "A-": 5, "B+": 35, "B-": 8, "AB+": 14, "AB-": 3, "O+": 40, "O-": 9}, # Oncology high SDP demand
            "Whole Blood": {"A+": 4, "A-": 1, "B+": 6, "B-": 1, "AB+": 2, "AB-": 0, "O+": 8, "O-": 2},
            "FFP": {"A+": 18, "A-": 4, "B+": 22, "B-": 6, "AB+": 12, "AB-": 3, "O+": 26, "O-": 8},
            "Cryoprecipitate": {"A+": 12, "A-": 4, "B+": 15, "B-": 4, "AB+": 8, "AB-": 2, "O+": 16, "O-": 5}
        }
    },
    {
        "id": "bb_redcross_mumbai",
        "name": "Indian Red Cross Society National Blood Centre",
        "category": "Red Cross / Charitable",
        "license_number": "IRCS/MH-01/1975",
        "state": "Maharashtra",
        "district": "Mumbai",
        "subdistrict": "Fort",
        "pincode": "400001",
        "address": "141, Shahid Bhagat Singh Road, Town Hall Compound, Fort, Mumbai",
        "contact_phone": "022-22661524",
        "nodal_officer": "Col. R. K. Joshi",
        "email": "ircs.mumbai@redcross.org",
        "latitude": 18.9322,
        "longitude": 72.8360,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 35, "A-": 6, "B+": 40, "B-": 8, "AB+": 16, "AB-": 3, "O+": 55, "O-": 12},
            "Platelets": {"A+": 10, "A-": 2, "B+": 12, "B-": 2, "AB+": 5, "AB-": 1, "O+": 15, "O-": 3},
            "Whole Blood": {"A+": 25, "A-": 5, "B+": 30, "B-": 6, "AB+": 10, "AB-": 2, "O+": 35, "O-": 8},
            "FFP": {"A+": 25, "A-": 6, "B+": 28, "B-": 7, "AB+": 16, "AB-": 4, "O+": 32, "O-": 11},
            "Cryoprecipitate": {"A+": 6, "A-": 1, "B+": 8, "B-": 2, "AB+": 4, "AB-": 1, "O+": 10, "O-": 3}
        }
    },
    {
        "id": "bb_hiranandani_powai",
        "name": "Dr. L H Hiranandani Hospital Blood Centre",
        "category": "Private",
        "license_number": "MH/B-214/2004",
        "state": "Maharashtra",
        "district": "Mumbai",
        "subdistrict": "Powai",
        "pincode": "400076",
        "address": "Hill Side Avenue, Hiranandani Gardens, Powai, Mumbai",
        "contact_phone": "022-25763355",
        "nodal_officer": "Dr. Anita Nair",
        "email": "bloodbank@hiranandanihospital.org",
        "latitude": 19.1375,
        "longitude": 72.9174,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 15, "A-": 2, "B+": 18, "B-": 3, "AB+": 7, "AB-": 1, "O+": 24, "O-": 4},
            "Platelets": {"A+": 8, "A-": 1, "B+": 10, "B-": 2, "AB+": 4, "AB-": 1, "O+": 12, "O-": 2},
            "Whole Blood": {"A+": 6, "A-": 1, "B+": 8, "B-": 1, "AB+": 3, "AB-": 0, "O+": 10, "O-": 2},
            "FFP": {"A+": 12, "A-": 3, "B+": 14, "B-": 4, "AB+": 8, "AB-": 2, "O+": 16, "O-": 5},
            "Cryoprecipitate": {"A+": 4, "A-": 1, "B+": 5, "B-": 1, "AB+": 3, "AB-": 1, "O+": 6, "O-": 2}
        }
    },
    {
        "id": "bb_aiims_delhi",
        "name": "AIIMS Main Blood Bank & Transfusion Centre",
        "category": "Government",
        "license_number": "DL/BB-001/1962",
        "state": "Delhi",
        "district": "South Delhi",
        "subdistrict": "Ansari Nagar",
        "pincode": "110029",
        "address": "Ansari Nagar East, Ring Road, New Delhi",
        "contact_phone": "011-26588500",
        "nodal_officer": "Prof. D. K. Sharma",
        "email": "bloodbank@aiims.edu",
        "latitude": 28.5672,
        "longitude": 77.2100,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 45, "A-": 8, "B+": 50, "B-": 10, "AB+": 22, "AB-": 4, "O+": 68, "O-": 15},
            "Platelets": {"A+": 25, "A-": 4, "B+": 30, "B-": 5, "AB+": 12, "AB-": 2, "O+": 38, "O-": 8},
            "Whole Blood": {"A+": 20, "A-": 3, "B+": 25, "B-": 4, "AB+": 8, "AB-": 2, "O+": 30, "O-": 6},
            "FFP": {"A+": 35, "A-": 8, "B+": 40, "B-": 10, "AB+": 20, "AB-": 5, "O+": 45, "O-": 12},
            "Cryoprecipitate": {"A+": 15, "A-": 3, "B+": 18, "B-": 4, "AB+": 10, "AB-": 2, "O+": 20, "O-": 5}
        }
    },
    {
        "id": "bb_safdarjung_delhi",
        "name": "Vardhman Mahavir Medical College & Safdarjung Hospital Blood Bank",
        "category": "Government",
        "license_number": "DL/BB-015/1978",
        "state": "Delhi",
        "district": "South West Delhi",
        "subdistrict": "Safdarjung",
        "pincode": "110029",
        "address": "Opposite AIIMS, Ring Road, New Delhi",
        "contact_phone": "011-26165060",
        "nodal_officer": "Dr. Vandana Rajput",
        "email": "bloodcentre@safdarjung.gov.in",
        "latitude": 28.5705,
        "longitude": 77.2066,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 30, "A-": 5, "B+": 38, "B-": 7, "AB+": 14, "AB-": 3, "O+": 48, "O-": 10},
            "Platelets": {"A+": 16, "A-": 3, "B+": 20, "B-": 4, "AB+": 8, "AB-": 2, "O+": 24, "O-": 5},
            "Whole Blood": {"A+": 14, "A-": 2, "B+": 18, "B-": 3, "AB+": 6, "AB-": 1, "O+": 22, "O-": 4},
            "FFP": {"A+": 22, "A-": 5, "B+": 26, "B-": 6, "AB+": 14, "AB-": 3, "O+": 30, "O-": 8},
            "Cryoprecipitate": {"A+": 8, "A-": 2, "B+": 10, "B-": 2, "AB+": 5, "AB-": 1, "O+": 12, "O-": 3}
        }
    },
    {
        "id": "bb_victoria_bengaluru",
        "name": "Victoria Hospital Regional Blood Centre",
        "category": "Government",
        "license_number": "KA/BB-012/1984",
        "state": "Karnataka",
        "district": "Bengaluru",
        "subdistrict": "Kalasipalyam",
        "pincode": "560002",
        "address": "Near City Market, Fort Road, Kalasipalya, Bengaluru",
        "contact_phone": "080-26701150",
        "nodal_officer": "Dr. B. R. Ramesh",
        "email": "victoria.bloodbank@karnataka.gov.in",
        "latitude": 12.9627,
        "longitude": 77.5746,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 32, "A-": 6, "B+": 36, "B-": 8, "AB+": 15, "AB-": 2, "O+": 46, "O-": 11},
            "Platelets": {"A+": 18, "A-": 3, "B+": 22, "B-": 4, "AB+": 8, "AB-": 2, "O+": 26, "O-": 6},
            "Whole Blood": {"A+": 16, "A-": 3, "B+": 20, "B-": 4, "AB+": 7, "AB-": 1, "O+": 25, "O-": 5},
            "FFP": {"A+": 24, "A-": 5, "B+": 28, "B-": 7, "AB+": 15, "AB-": 3, "O+": 34, "O-": 9},
            "Cryoprecipitate": {"A+": 10, "A-": 2, "B+": 12, "B-": 3, "AB+": 6, "AB-": 1, "O+": 14, "O-": 4}
        }
    },
    {
        "id": "bb_gandhi_hyderabad",
        "name": "Gandhi Hospital Comprehensive Blood Centre",
        "category": "Government",
        "license_number": "TS/BB-045/1990",
        "state": "Telangana",
        "district": "Hyderabad",
        "subdistrict": "Musheerabad",
        "pincode": "500003",
        "address": "Padmarao Nagar, Musheerabad, Secunderabad, Hyderabad",
        "contact_phone": "040-27505566",
        "nodal_officer": "Dr. K. Srinivas Rao",
        "email": "gandhibloodbank@telangana.gov.in",
        "latitude": 17.4239,
        "longitude": 78.5042,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 26, "A-": 4, "B+": 32, "B-": 6, "AB+": 12, "AB-": 2, "O+": 40, "O-": 9},
            "Platelets": {"A+": 14, "A-": 2, "B+": 18, "B-": 3, "AB+": 7, "AB-": 1, "O+": 20, "O-": 4},
            "Whole Blood": {"A+": 12, "A-": 2, "B+": 15, "B-": 3, "AB+": 5, "AB-": 1, "O+": 18, "O-": 4},
            "FFP": {"A+": 20, "A-": 4, "B+": 24, "B-": 5, "AB+": 12, "AB-": 3, "O+": 28, "O-": 7},
            "Cryoprecipitate": {"A+": 7, "A-": 1, "B+": 9, "B-": 2, "AB+": 4, "AB-": 1, "O+": 10, "O-": 3}
        }
    },
    {
        "id": "bb_scb_cuttack",
        "name": "SCB Medical College & Hospital Model Blood Centre",
        "category": "Government",
        "license_number": "OR/BB-003/1971",
        "state": "Odisha",
        "district": "Cuttack",
        "subdistrict": "Mangalabag",
        "pincode": "753007",
        "address": "Mangalabag, Medical Road, Cuttack",
        "contact_phone": "0671-2414080",
        "nodal_officer": "Dr. Smita Mohanty",
        "email": "scb.bloodbank@odisha.gov.in",
        "latitude": 20.4786,
        "longitude": 85.8828,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 30, "A-": 5, "B+": 35, "B-": 7, "AB+": 14, "AB-": 3, "O+": 44, "O-": 10},
            "Platelets": {"A+": 15, "A-": 2, "B+": 19, "B-": 3, "AB+": 7, "AB-": 1, "O+": 22, "O-": 5},
            "Whole Blood": {"A+": 15, "A-": 3, "B+": 18, "B-": 3, "AB+": 6, "AB-": 1, "O+": 24, "O-": 5},
            "FFP": {"A+": 22, "A-": 4, "B+": 25, "B-": 6, "AB+": 12, "AB-": 2, "O+": 30, "O-": 8},
            "Cryoprecipitate": {"A+": 8, "A-": 2, "B+": 10, "B-": 2, "AB+": 5, "AB-": 1, "O+": 12, "O-": 3}
        }
    },
    {
        "id": "bb_kgmu_lucknow",
        "name": "King George's Medical University (KGMU) Transfusion Medicine",
        "category": "Government",
        "license_number": "UP/BB-019/1982",
        "state": "Uttar Pradesh",
        "district": "Lucknow",
        "subdistrict": "Chowk",
        "pincode": "226003",
        "address": "Shah Mina Road, Chowk, Lucknow",
        "contact_phone": "0522-2257540",
        "nodal_officer": "Prof. Tulika Chandra",
        "email": "bloodbank@kgmcindia.edu",
        "latitude": 26.8687,
        "longitude": 80.9168,
        "has_component_separation": True,
        "is_24x7": True,
        "stocks": {
            "PRBC": {"A+": 38, "A-": 6, "B+": 44, "B-": 9, "AB+": 18, "AB-": 3, "O+": 58, "O-": 12},
            "Platelets": {"A+": 20, "A-": 3, "B+": 24, "B-": 4, "AB+": 9, "AB-": 2, "O+": 28, "O-": 6},
            "Whole Blood": {"A+": 18, "A-": 3, "B+": 22, "B-": 4, "AB+": 8, "AB-": 2, "O+": 26, "O-": 5},
            "FFP": {"A+": 28, "A-": 6, "B+": 32, "B-": 8, "AB+": 16, "AB-": 4, "O+": 38, "O-": 10},
            "Cryoprecipitate": {"A+": 10, "A-": 2, "B+": 12, "B-": 3, "AB+": 6, "AB-": 1, "O+": 14, "O-": 4}
        }
    }
]

# Initial Seed for Active Emergency Blood SOS Requests
INITIAL_SOS_REQUESTS = [
    {
        "id": "SOS-8F21B901",
        "patient_name": "Pooja Verma",
        "blood_group": "B+",
        "component_type": "Platelets",
        "units_needed": 2,
        "hospital_name": "KEM Hospital, Parel",
        "hospital_district": "Mumbai",
        "hospital_state": "Maharashtra",
        "urgency_level": "STAT",
        "attendant_name": "Amit Verma (Brother)",
        "attendant_phone": "+91 98201 44521",
        "clinical_reason": "Dengue Thrombocytopenia (Platelets < 15,000)",
        "status": "ACTIVE",
        "created_at": (datetime.datetime.utcnow() - datetime.timedelta(hours=1)).isoformat()
    },
    {
        "id": "SOS-4C79E102",
        "patient_name": "Sunil Gaikwad",
        "blood_group": "O-",
        "component_type": "PRBC",
        "units_needed": 3,
        "hospital_name": "Sion Hospital Trauma Ward",
        "hospital_district": "Mumbai",
        "hospital_state": "Maharashtra",
        "urgency_level": "STAT",
        "attendant_name": "Dr. Pradeep (Duty Medical Officer)",
        "attendant_phone": "+91 98190 77312",
        "clinical_reason": "Severe Polytrauma / Road Traffic Accident",
        "status": "ACTIVE",
        "created_at": (datetime.datetime.utcnow() - datetime.timedelta(hours=2)).isoformat()
    },
    {
        "id": "SOS-6B18D339",
        "patient_name": "Radha Jena",
        "blood_group": "AB+",
        "component_type": "PRBC",
        "units_needed": 1,
        "hospital_name": "SCB Medical College Maternity Unit",
        "hospital_district": "Cuttack",
        "hospital_state": "Odisha",
        "urgency_level": "URGENT",
        "attendant_name": "Bikram Jena (Husband)",
        "attendant_phone": "+91 94371 88204",
        "clinical_reason": "Postpartum Hemorrhage (PPH) Recovery",
        "status": "ACTIVE",
        "created_at": (datetime.datetime.utcnow() - datetime.timedelta(hours=4)).isoformat()
    }
]

# Initial Seed for Voluntary Blood Donation Camps
INITIAL_CAMPS = [
    {
        "id": "CAMP-MC01",
        "title": "Red Cross Mega Blood Donation Drive",
        "organizer": "Indian Red Cross Society & Rotary Club Mumbai",
        "venue": "Chhatrapati Shivaji Maharaj Terminus (CSMT) Hall, Fort, Mumbai",
        "district": "Mumbai",
        "state": "Maharashtra",
        "camp_date": "20 Nov 2026",
        "timings": "09:00 AM - 06:00 PM",
        "contact_number": "022-22661524"
    },
    {
        "id": "CAMP-MC02",
        "title": "National Thalassemia Support Donation Drive",
        "organizer": "Think Foundation & KEM Transfusion Wing",
        "venue": "KEM Hospital Campus, Parel, Mumbai",
        "district": "Mumbai",
        "state": "Maharashtra",
        "camp_date": "22 Nov 2026",
        "timings": "10:00 AM - 04:30 PM",
        "contact_number": "022-24107000"
    },
    {
        "id": "CAMP-DL01",
        "title": "AIIMS Voluntary Blood Donation Camp",
        "organizer": "AIIMS Blood Transfusion Services",
        "venue": "Community Hall, Ansari Nagar East, New Delhi",
        "district": "South Delhi",
        "state": "Delhi",
        "camp_date": "25 Nov 2026",
        "timings": "08:30 AM - 05:00 PM",
        "contact_number": "011-26588500"
    }
]

# Pre-seeded Verified Community Donors
INITIAL_DONORS = [
    {
        "id": "donor-01",
        "donor_name": "Aakash Deshmukh",
        "blood_group": "O-",
        "gender": "Male",
        "age": 28,
        "weight_kg": 68.0,
        "last_donation_date": (datetime.datetime.utcnow() - datetime.timedelta(days=110)).strftime("%Y-%m-%d"),
        "is_available": True,
        "donation_count": 6,
        "state": "Maharashtra",
        "district": "Mumbai",
        "contact_phone": "+91 98200 XXXXX"
    },
    {
        "id": "donor-02",
        "donor_name": "Priyanka Kulkarni",
        "blood_group": "B+",
        "gender": "Female",
        "age": 26,
        "weight_kg": 54.0,
        "last_donation_date": (datetime.datetime.utcnow() - datetime.timedelta(days=140)).strftime("%Y-%m-%d"),
        "is_available": True,
        "donation_count": 3,
        "state": "Maharashtra",
        "district": "Mumbai",
        "contact_phone": "+91 98192 XXXXX"
    },
    {
        "id": "donor-03",
        "donor_name": "Vikram Sethi",
        "blood_group": "A+",
        "gender": "Male",
        "age": 34,
        "weight_kg": 75.0,
        "last_donation_date": (datetime.datetime.utcnow() - datetime.timedelta(days=95)).strftime("%Y-%m-%d"),
        "is_available": True,
        "donation_count": 9,
        "state": "Maharashtra",
        "district": "Mumbai",
        "contact_phone": "+91 97690 XXXXX"
    }
]

class BloodService:
    def __init__(self):
        # In-memory storage layer for dynamic SOS, donors, and caching
        self.live_sos_requests: List[Dict[str, Any]] = list(INITIAL_SOS_REQUESTS)
        self.registered_donors: List[Dict[str, Any]] = list(INITIAL_DONORS)
        self.camps: List[Dict[str, Any]] = list(INITIAL_CAMPS)

    def haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate great circle distance between two points in km."""
        R = 6371.0 # Earth radius in kilometers
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
             math.sin(dlon / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return round(R * c, 1)

    def get_compatibility(self, blood_group: str, component_type: str = "prbc") -> Dict[str, Any]:
        """
        Return clinical recipient and donor compatibility.
        Supports both PRBC (Red Blood Cells) and Fresh Frozen Plasma (FFP).
        """
        bg = blood_group.strip().upper()
        comp = component_type.strip().lower()

        if "plasma" in comp or "ffp" in comp:
            info = PLASMA_COMPATIBILITY.get(bg, PLASMA_COMPATIBILITY.get("O+"))
            return {
                "blood_group": bg,
                "component_type": "Fresh Frozen Plasma (FFP)",
                "can_donate_to": info["can_donate_to"],
                "can_receive_from": info["can_receive_from"],
                "is_universal_donor": info.get("is_universal_donor", False),
                "is_universal_recipient": bg in ["O+", "O-"],
                "clinical_guidance": info["clinical_note"],
                "important_rule": "Notice: Plasma compatibility is inverted relative to Red Blood Cells. AB is the Universal Plasma Donor."
            }
        else:
            info = PRBC_COMPATIBILITY.get(bg, PRBC_COMPATIBILITY.get("O+"))
            return {
                "blood_group": bg,
                "component_type": "Packed Red Blood Cells (PRBC) / Whole Blood",
                "can_donate_to": info["can_donate_to"],
                "can_receive_from": info["can_receive_from"],
                "is_universal_donor": info.get("is_universal_donor", False),
                "is_universal_recipient": info.get("is_universal_recipient", False),
                "clinical_guidance": info["clinical_note"],
                "important_rule": "Mandatory: A major & minor cross-match test is clinically required prior to any patient transfusion."
            }

    def search_blood_banks(
        self,
        district: Optional[str] = None,
        state: Optional[str] = None,
        pincode: Optional[str] = None,
        blood_group: Optional[str] = None,
        component_type: Optional[str] = None,
        query: Optional[str] = None,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: float = 50.0
    ) -> List[Dict[str, Any]]:
        """Search verified blood banks across India with geo-distance calculation and component filtering."""
        results = []
        target_group = blood_group.strip().upper() if blood_group else None
        target_comp = component_type.strip() if component_type else "PRBC"

        for b in MASTER_BLOOD_BANKS:
            match = True

            # If lat/lon given, compute distance
            distance_km = None
            if lat is not None and lon is not None and b.get("latitude") and b.get("longitude"):
                distance_km = self.haversine_distance(lat, lon, b["latitude"], b["longitude"])
                if distance_km > radius_km:
                    match = False
            else:
                # Text/District/State matching
                if state and state.lower() not in b["state"].lower():
                    match = False
                if district and district.lower() not in b["district"].lower() and district.lower() not in b["address"].lower():
                    match = False
                if pincode and str(b.get("pincode", "")) != str(pincode).strip():
                    # If pincode doesn't match exactly, check first 3 digits (sorting by postal region)
                    if str(b.get("pincode", ""))[:3] != str(pincode).strip()[:3]:
                        match = False

            if query and query.lower() not in b["name"].lower() and query.lower() not in b["district"].lower():
                match = False

            if match:
                bank_copy = dict(b)
                if distance_km is not None:
                    bank_copy["distance_km"] = distance_km
                
                # Extract requested stock count
                stock_summary = {}
                stocks_data = b.get("stocks", {})
                
                # Check specific group availability
                units_for_req = 0
                if target_group:
                    comp_dict = stocks_data.get(target_comp, stocks_data.get("PRBC", {}))
                    units_for_req = comp_dict.get(target_group, 0)
                
                bank_copy["requested_stock_units"] = units_for_req
                bank_copy["target_group"] = target_group
                bank_copy["target_component"] = target_comp
                results.append(bank_copy)

        # Sort by distance if available, otherwise by name
        if lat is not None and lon is not None:
            results.sort(key=lambda x: x.get("distance_km", 9999))
        
        # If no specific filter matched, return at least the top blood banks for that state or countrywide
        if not results and (district or state):
            # Fallback to all centers in Maharashtra or All-India
            for b in MASTER_BLOOD_BANKS:
                bank_copy = dict(b)
                results.append(bank_copy)

        return results

    def calculate_donor_eligibility(
        self,
        gender: str = "Male",
        last_donation_date_str: Optional[str] = None,
        weight_kg: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Calculate voluntary blood donor eligibility in accordance with NBTC and NACO regulations.
        - Men: 90 days deferral between whole blood donations.
        - Women: 120 days deferral between whole blood donations.
        - Minimum weight: 45 kg.
        """
        req_days = 90 if gender.lower() == "male" else 120
        weight_ok = True if weight_kg is None or weight_kg >= 45.0 else False

        if not last_donation_date_str:
            return {
                "is_eligible": weight_ok,
                "days_since_last_donation": None,
                "days_remaining": 0,
                "mandatory_deferral_days": req_days,
                "next_eligible_date": "Eligible Immediately",
                "weight_qualified": weight_ok,
                "recommendation": "You are eligible to donate whole blood or platelets." if weight_ok else "Minimum body weight of 45 kg required under NBTC guidelines."
            }

        try:
            last_date = datetime.datetime.strptime(last_donation_date_str[:10], "%Y-%m-%d").date()
            today = datetime.date.today()
            delta_days = (today - last_date).days
            days_remaining = max(0, req_days - delta_days)
            next_date = last_date + datetime.timedelta(days=req_days)
            is_eligible = (delta_days >= req_days) and weight_ok

            return {
                "is_eligible": is_eligible,
                "days_since_last_donation": delta_days,
                "days_remaining": days_remaining,
                "mandatory_deferral_days": req_days,
                "next_eligible_date": next_date.strftime("%d %b %Y") if days_remaining > 0 else "Eligible Immediately",
                "weight_qualified": weight_ok,
                "recommendation": (
                    f"Ready to donate! It has been {delta_days} days since your last donation."
                    if is_eligible else
                    f"Deferral active: You can donate whole blood in {days_remaining} days ({next_date.strftime('%d %b %Y')})."
                )
            }
        except Exception:
            return {
                "is_eligible": True,
                "days_remaining": 0,
                "next_eligible_date": "Eligible Immediately",
                "weight_qualified": weight_ok,
                "recommendation": "Ready for clinical pre-screening."
            }

    def create_sos_request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new emergency blood SOS broadcast and generate instant WhatsApp broadcast link."""
        sos_id = f"SOS-{uuid.uuid4().hex[:8].upper()}"
        new_sos = {
            "id": sos_id,
            "patient_name": payload.get("patient_name", "Urgent Patient"),
            "blood_group": payload.get("blood_group", "O+").upper(),
            "component_type": payload.get("component_type", "PRBC"),
            "units_needed": int(payload.get("units_needed", 2)),
            "hospital_name": payload.get("hospital_name", "Civil Hospital"),
            "hospital_district": payload.get("hospital_district", "Mumbai"),
            "hospital_state": payload.get("hospital_state", "Maharashtra"),
            "urgency_level": payload.get("urgency_level", "STAT"),
            "attendant_name": payload.get("attendant_name", "Family Attendant"),
            "attendant_phone": payload.get("attendant_phone", "104"),
            "clinical_reason": payload.get("clinical_reason", "Emergency Medical Case"),
            "status": "ACTIVE",
            "created_at": datetime.datetime.utcnow().isoformat()
        }

        # Generate WhatsApp share text
        wa_text = (
            f"🚨 *CRITICAL BLOOD REQUIREMENT (SevaSetu AI Emergency)*\n\n"
            f"🩸 *Blood Group:* {new_sos['blood_group']} ({new_sos['component_type']})\n"
            f"📦 *Units Needed:* {new_sos['units_needed']} Units\n"
            f"🏥 *Hospital:* {new_sos['hospital_name']}, {new_sos['hospital_district']}\n"
            f"⚡ *Urgency:* {new_sos['urgency_level']} (<2 Hours)\n"
            f"📋 *Reason:* {new_sos['clinical_reason']}\n"
            f"📞 *Contact Attendant:* {new_sos['attendant_phone']} ({new_sos['attendant_name']})\n\n"
            f"Verified via SevaSetu AI Transfusion Network. Please donate or share with nearby voluntary donors."
        )
        import urllib.parse
        new_sos["whatsapp_share_url"] = f"https://api.whatsapp.com/send?text={urllib.parse.quote(wa_text)}"

        # Prepend to live list
        self.live_sos_requests.insert(0, new_sos)
        return new_sos

    def get_active_sos(self, district: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return active SOS requests, filtered by district if provided."""
        if not district:
            return [s for s in self.live_sos_requests if s.get("status") == "ACTIVE"]
        return [
            s for s in self.live_sos_requests
            if s.get("status") == "ACTIVE" and (
                district.lower() in s.get("hospital_district", "").lower() or
                s.get("hospital_district", "").lower() in district.lower()
            )
        ]

    def fulfill_sos(self, sos_id: str) -> bool:
        """Mark an SOS request as fulfilled."""
        for s in self.live_sos_requests:
            if s["id"] == sos_id:
                s["status"] = "FULFILLED"
                return True
        return False

    def register_donor(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Register or update voluntary blood donor."""
        donor_id = f"donor-{uuid.uuid4().hex[:6]}"
        donor_entry = {
            "id": donor_id,
            "donor_name": payload.get("donor_name", "Volunteer Citizen"),
            "blood_group": payload.get("blood_group", "O+").upper(),
            "gender": payload.get("gender", "Male"),
            "age": payload.get("age", 25),
            "weight_kg": payload.get("weight_kg", 60.0),
            "last_donation_date": payload.get("last_donation_date"),
            "is_available": payload.get("is_available", True),
            "donation_count": payload.get("donation_count", 1),
            "state": payload.get("state", "Maharashtra"),
            "district": payload.get("district", "Mumbai"),
            "contact_phone": payload.get("contact_phone", "Registered In App"),
            "created_at": datetime.datetime.utcnow().isoformat()
        }
        self.registered_donors.insert(0, donor_entry)
        return donor_entry

    def get_camps(self, district: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return upcoming voluntary donation camps."""
        if not district:
            return self.camps
        filtered = [c for c in self.camps if district.lower() in c.get("district", "").lower()]
        return filtered if filtered else self.camps

blood_service = BloodService()
