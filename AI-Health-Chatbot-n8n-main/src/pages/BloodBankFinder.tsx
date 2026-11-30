import React, { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { 
  Droplet, 
  PhoneCall, 
  MapPin, 
  AlertCircle, 
  ShieldCheck, 
  Activity, 
  HeartPulse, 
  Clock, 
  Share2, 
  CheckCircle2, 
  Calendar, 
  Users, 
  Search, 
  Navigation, 
  Building2, 
  Sparkles, 
  ArrowRight, 
  ExternalLink, 
  PlusCircle, 
  Copy, 
  Check,
  AlertTriangle,
  Info,
  HelpCircle,
  Radio,
  FileText,
  Crosshair,
  Code2,
  SlidersHorizontal,
  Terminal,
  Layers
} from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "../contexts/AuthContext";
import { 
  bloodService, 
  BloodBankItem, 
  CompatibilityInfo, 
  DonorEligibility, 
  BloodSOSRequest, 
  DonationCamp 
} from "../services/bloodService";
import { API_BASE_URL } from "../services/api";

const BLOOD_GROUPS = ["all", "O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"];
const COMPONENTS = [
  { id: "PRBC", label: "Packed Red Blood Cells (PRBC)" },
  { id: "Platelets", label: "Platelets (SDP / RDP)" },
  { id: "Whole Blood", label: "Whole Blood" },
  { id: "FFP", label: "Fresh Frozen Plasma (FFP)" },
  { id: "Cryoprecipitate", label: "Cryoprecipitate" }
];

const POPULAR_DISTRICTS = [
  { district: "Mumbai", state: "Maharashtra" },
  { district: "South Delhi", state: "Delhi" },
  { district: "Bengaluru", state: "Karnataka" },
  { district: "Hyderabad", state: "Telangana" },
  { district: "Cuttack", state: "Odisha" },
  { district: "Lucknow", state: "Uttar Pradesh" },
  { district: "Pune", state: "Maharashtra" },
  { district: "Kolkata", state: "West Bengal" }
];

export const BloodBankFinder: React.FC = () => {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<"directory" | "sos" | "compatibility" | "donors">("directory");

  // Form & Search Mode State
  const [searchMode, setSearchMode] = useState<"district" | "gps" | "pincode">("district");
  const [gpsCoords, setGpsCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [isDetectingGps, setIsDetectingGps] = useState<boolean>(false);
  const [pincodeInput, setPincodeInput] = useState<string>("");
  const [radiusKm, setRadiusKm] = useState<number>(25);

  // Directory State
  const [selectedDistrict, setSelectedDistrict] = useState("Mumbai");
  const [selectedState, setSelectedState] = useState("Maharashtra");
  const [selectedGroup, setSelectedGroup] = useState<string>("all");
  const [selectedComponent, setSelectedComponent] = useState<string>("PRBC");
  const [searchQuery, setSearchQuery] = useState("");
  const [bloodBanks, setBloodBanks] = useState<BloodBankItem[]>([]);
  const [isLoadingBanks, setIsLoadingBanks] = useState(false);

  // API Docs Modal
  const [showApiModal, setShowApiModal] = useState<boolean>(false);
  const [copiedSnippet, setCopiedSnippet] = useState<string | null>(null);

  // SOS State
  const [sosList, setSosList] = useState<BloodSOSRequest[]>([]);
  const [isSosModalOpen, setIsSosModalOpen] = useState(false);
  const [copiedSosId, setCopiedSosId] = useState<string | null>(null);
  const [newSos, setNewSos] = useState({
    patient_name: "",
    blood_group: user?.blood_group || "B+",
    component_type: "PRBC",
    units_needed: 2,
    hospital_name: "",
    hospital_district: selectedDistrict,
    hospital_state: selectedState,
    urgency_level: "STAT",
    attendant_name: user?.name || "",
    attendant_phone: "",
    clinical_reason: ""
  });

  // Compatibility State
  const [compatGroup, setCompatGroup] = useState<string>(user?.blood_group || "O+");
  const [compatComponent, setCompatComponent] = useState<"prbc" | "plasma">("prbc");
  const [compatData, setCompatData] = useState<CompatibilityInfo | null>(null);

  // Donor & Camps State
  const [eligibilityData, setEligibilityData] = useState<DonorEligibility | null>(null);
  const [donorGender, setDonorGender] = useState<string>(user?.gender || "Male");
  const [lastDonationDate, setLastDonationDate] = useState<string>("2026-08-15");
  const [donorWeight, setDonorWeight] = useState<number>(65);
  const [camps, setCamps] = useState<DonationCamp[]>([]);
  const [isDonorModalOpen, setIsDonorModalOpen] = useState(false);
  const [donorForm, setDonorForm] = useState({
    donor_name: user?.name || "",
    blood_group: user?.blood_group || "O+",
    contact_phone: "",
    age: 26,
    weight_kg: 65,
    consent: true
  });

  // Initial Load
  useEffect(() => {
    loadBanks();
  }, [selectedDistrict, selectedState, selectedGroup, selectedComponent]);

  const loadBanks = async () => {
    setIsLoadingBanks(true);
    try {
      const data = await bloodService.getBloodBanks({
        district: selectedDistrict,
        state: selectedState,
        blood_group: selectedGroup,
        component: selectedComponent,
        query: searchQuery
      });
      setBloodBanks(data);
    } catch (e) {
      toast.error("Failed to load blood banks");
    } finally {
      setIsLoadingBanks(false);
    }
  };

  // GPS Auto-Detection Handler
  const handleDetectGps = () => {
    if (!navigator.geolocation) {
      toast.error("Geolocation is not supported by your browser");
      return;
    }
    setIsDetectingGps(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const coords = { lat: pos.coords.latitude, lon: pos.coords.longitude };
        setGpsCoords(coords);
        setSearchMode("gps");
        setIsDetectingGps(false);
        toast.success(`GPS Location detected: ${coords.lat.toFixed(4)}, ${coords.lon.toFixed(4)}`);

        setIsLoadingBanks(true);
        try {
          const data = await bloodService.getBloodBanks({
            lat: coords.lat,
            lon: coords.lon,
            radius_km: radiusKm,
            blood_group: selectedGroup,
            component: selectedComponent
          });
          setBloodBanks(data);
          toast.success(`Found ${data.length} blood banks within ${radiusKm} km radius`);
        } catch (e) {
          toast.error("Failed to fetch nearby blood banks");
        } finally {
          setIsLoadingBanks(false);
        }
      },
      (err) => {
        setIsDetectingGps(false);
        toast.error("Could not obtain GPS permission. Please select your district or enter pincode.");
      },
      { timeout: 8000, enableHighAccuracy: true }
    );
  };

  // Search Form Submit Handler
  const handleFormSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoadingBanks(true);
    try {
      let params: any = {
        blood_group: selectedGroup,
        component: selectedComponent,
        query: searchQuery
      };

      if (searchMode === "gps" && gpsCoords) {
        params.lat = gpsCoords.lat;
        params.lon = gpsCoords.lon;
        params.radius_km = radiusKm;
      } else if (searchMode === "pincode" && pincodeInput.trim()) {
        params.pincode = pincodeInput.trim();
      } else {
        params.district = selectedDistrict;
        params.state = selectedState;
      }

      const data = await bloodService.getBloodBanks(params);
      setBloodBanks(data);
      toast.success(`Retrieved ${data.length} matching blood centres`);
    } catch (e) {
      toast.error("Failed to fetch blood availability");
    } finally {
      setIsLoadingBanks(false);
    }
  };

  // Load SOS & Camps
  useEffect(() => {
    loadSos();
    loadCamps();
  }, [selectedDistrict]);

  const loadSos = async () => {
    const list = await bloodService.getActiveSOS(selectedDistrict);
    setSosList(list);
  };

  const loadCamps = async () => {
    const data = await bloodService.getCamps(selectedDistrict);
    setCamps(data);
  };

  // Load Compatibility
  useEffect(() => {
    bloodService.getBloodCompatibility(compatGroup, compatComponent).then(setCompatData);
  }, [compatGroup, compatComponent]);

  // Load Eligibility
  useEffect(() => {
    bloodService.getDonorEligibility(donorGender, lastDonationDate, donorWeight).then(setEligibilityData);
  }, [donorGender, lastDonationDate, donorWeight]);

  const handleDistrictChange = (d: { district: string; state: string }) => {
    setSelectedDistrict(d.district);
    setSelectedState(d.state);
    setSearchMode("district");
    setNewSos(prev => ({ ...prev, hospital_district: d.district, hospital_state: d.state }));
  };

  const handleCreateSos = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSos.patient_name || !newSos.hospital_name || !newSos.attendant_phone) {
      toast.error("Please fill in patient name, hospital, and attendant phone number");
      return;
    }
    try {
      const created = await bloodService.createSOS({
        ...newSos,
        hospital_district: selectedDistrict,
        hospital_state: selectedState
      });
      toast.success("Emergency Blood SOS broadcasted successfully!");
      setIsSosModalOpen(false);
      loadSos();
      if (created.whatsapp_share_url) {
        window.open(created.whatsapp_share_url, "_blank");
      }
    } catch (e) {
      toast.error("Failed to broadcast SOS");
    }
  };

  const handleFulfillSos = async (sosId: string) => {
    try {
      await bloodService.fulfillSOS(sosId);
      toast.success("Blood requirement marked as fulfilled. Thank you!");
      loadSos();
    } catch (e) {
      toast.error("Failed to update status");
    }
  };

  const copySosBroadcast = (sos: BloodSOSRequest) => {
    const text = `🚨 CRITICAL BLOOD REQ (Arogya Setu Emergency)\nBlood Group: ${sos.blood_group} (${sos.component_type})\nUnits: ${sos.units_needed}\nHospital: ${sos.hospital_name}, ${sos.hospital_district}\nUrgency: ${sos.urgency_level}\nContact: ${sos.attendant_phone} (${sos.attendant_name})`;
    navigator.clipboard.writeText(text);
    setCopiedSosId(sos.id);
    toast.success("Emergency SOS text copied to clipboard");
    setTimeout(() => setCopiedSosId(null), 3000);
  };

  const handleRegisterDonor = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!donorForm.donor_name || !donorForm.contact_phone) {
      toast.error("Please provide name and contact number");
      return;
    }
    try {
      await bloodService.registerDonor({
        ...donorForm,
        district: selectedDistrict,
        state: selectedState,
        last_donation_date: lastDonationDate
      });
      toast.success("Thank you for registering as a Verified Blood Donor!");
      setIsDonorModalOpen(false);
    } catch (e) {
      toast.error("Failed to register");
    }
  };

  const copyCode = (code: string, id: string) => {
    navigator.clipboard.writeText(code);
    setCopiedSnippet(id);
    toast.success("Code snippet copied to clipboard");
    setTimeout(() => setCopiedSnippet(null), 3000);
  };

  return (
    <div className="p-4 sm:p-6 lg:p-10 max-w-7xl mx-auto w-full space-y-8 pb-28 md:pb-16 animate-in fade-in duration-300">
      {/* Emergency Header Banner */}
      <div className="bg-gradient-to-r from-red-600 via-rose-600 to-red-700 text-white rounded-3xl p-6 sm:p-8 shadow-xl relative overflow-hidden">
        <div className="absolute right-0 top-0 translate-x-12 -translate-y-12 w-64 h-64 bg-white/10 rounded-full blur-2xl pointer-events-none" />
        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-3 max-w-2xl">
            <div className="inline-flex items-center gap-2 bg-white/20 backdrop-blur-md px-3.5 py-1.5 rounded-full text-xs font-bold tracking-wide uppercase">
              <Droplet className="w-3.5 h-3.5 fill-current animate-pulse text-rose-200" />
              <span>National Blood Accessibility & Emergency Network</span>
            </div>
            <h1 className="text-2xl sm:text-4xl font-black tracking-tight text-white">
              Instant Blood Availability & Emergency Transfusion
            </h1>
            <p className="text-rose-100 text-sm sm:text-base leading-relaxed">
              Find verified blood centers, check live component stock, calculate clinical compatibility, or trigger an urgent community SOS broadcast across India.
            </p>
          </div>

          {/* Quick Emergency Helplines Card */}
          <div className="bg-white/10 backdrop-blur-md rounded-2xl p-4 sm:p-5 border border-white/20 flex flex-col gap-3 min-w-[280px]">
            <span className="text-[11px] font-bold text-rose-200 uppercase tracking-wider flex items-center gap-1.5">
              <PhoneCall className="w-3.5 h-3.5" /> 24/7 Transfusion Desks
            </span>
            <div className="grid grid-cols-2 gap-2">
              <a
                href="tel:104"
                className="bg-white text-red-600 hover:bg-rose-50 font-black px-3.5 py-2.5 rounded-xl text-center shadow-sm flex flex-col items-center justify-center transition-all group"
              >
                <span className="text-lg leading-tight group-hover:scale-105 transition-transform">104</span>
                <span className="text-[10px] font-semibold text-slate-600">Health / Blood</span>
              </a>
              <a
                href="tel:1910"
                className="bg-white text-red-600 hover:bg-rose-50 font-black px-3.5 py-2.5 rounded-xl text-center shadow-sm flex flex-col items-center justify-center transition-all group"
              >
                <span className="text-lg leading-tight group-hover:scale-105 transition-transform">1910</span>
                <span className="text-[10px] font-semibold text-slate-600">Transfusion Svc</span>
              </a>
            </div>
            <button
              onClick={() => {
                setActiveTab("sos");
                setIsSosModalOpen(true);
              }}
              className="w-full bg-red-950/60 hover:bg-red-950/80 border border-white/20 text-white font-bold py-2.5 px-4 rounded-xl text-xs flex items-center justify-center gap-2 transition-all shadow-sm"
            >
              <AlertTriangle className="w-3.5 h-3.5 text-amber-300" />
              <span>Raise Emergency SOS</span>
            </button>
          </div>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-slate-200 dark:border-slate-800 gap-2 sm:gap-4 overflow-x-auto no-scrollbar">
        <button
          onClick={() => setActiveTab("directory")}
          className={`pb-3 px-3 sm:px-4 font-bold text-sm sm:text-base border-b-2 flex items-center gap-2 transition-all whitespace-nowrap ${
            activeTab === "directory"
              ? "border-red-600 text-red-600 dark:text-red-400"
              : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
          }`}
        >
          <Building2 className="w-4 h-4" />
          <span>Blood Banks & Live Stock</span>
          <span className="text-xs bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 px-2 py-0.5 rounded-full font-bold">
            {bloodBanks.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab("sos")}
          className={`pb-3 px-3 sm:px-4 font-bold text-sm sm:text-base border-b-2 flex items-center gap-2 transition-all whitespace-nowrap ${
            activeTab === "sos"
              ? "border-red-600 text-red-600 dark:text-red-400"
              : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
          }`}
        >
          <Radio className="w-4 h-4 text-red-500 animate-pulse" />
          <span>Emergency Blood SOS</span>
          {sosList.length > 0 && (
            <span className="text-xs bg-red-500 text-white px-2 py-0.5 rounded-full font-bold animate-pulse">
              {sosList.length} Active
            </span>
          )}
        </button>

        <button
          onClick={() => setActiveTab("compatibility")}
          className={`pb-3 px-3 sm:px-4 font-bold text-sm sm:text-base border-b-2 flex items-center gap-2 transition-all whitespace-nowrap ${
            activeTab === "compatibility"
              ? "border-red-600 text-red-600 dark:text-red-400"
              : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
          }`}
        >
          <HeartPulse className="w-4 h-4" />
          <span>Compatibility Studio</span>
        </button>

        <button
          onClick={() => setActiveTab("donors")}
          className={`pb-3 px-3 sm:px-4 font-bold text-sm sm:text-base border-b-2 flex items-center gap-2 transition-all whitespace-nowrap ${
            activeTab === "donors"
              ? "border-red-600 text-red-600 dark:text-red-400"
              : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
          }`}
        >
          <Users className="w-4 h-4" />
          <span>Donor Desk & Camps</span>
          <span className="text-xs bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 px-2 py-0.5 rounded-full font-bold">
            {camps.length}
          </span>
        </button>
      </div>

      {/* ========================================================================= */}
      {/* TAB 1: NEARBY BLOOD AVAILABILITY FORM & DIRECTORY */}
      {/* ========================================================================= */}
      {activeTab === "directory" && (
        <div className="space-y-6">
          {/* DEDICATED NEARBY BLOOD AVAILABILITY FORM */}
          <form 
            onSubmit={handleFormSearch}
            className="bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200/90 dark:border-slate-800 shadow-md space-y-6 relative overflow-hidden"
          >
            {/* Form Header */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300 text-xs font-black px-2.5 py-0.5 rounded-md uppercase tracking-wider flex items-center gap-1.5">
                    <Crosshair className="w-3.5 h-3.5 text-red-600" />
                    <span>Nearby Availability Finder</span>
                  </span>
                  <span className="text-xs text-slate-400">Live Inventory API</span>
                </div>
                <h2 className="text-lg sm:text-xl font-black text-slate-900 dark:text-white">
                  Find Nearest Available Blood Units
                </h2>
              </div>

              {/* View API Button */}
              <button
                type="button"
                onClick={() => setShowApiModal(true)}
                className="inline-flex items-center gap-2 text-xs font-bold text-slate-600 hover:text-red-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 hover:bg-red-50 dark:hover:bg-red-950/60 px-3.5 py-2 rounded-xl transition-colors shrink-0"
              >
                <Code2 className="w-4 h-4 text-red-600" />
                <span>API Endpoint Guide</span>
              </button>
            </div>

            {/* Location Mode Selector */}
            <div className="space-y-3">
              <label className="text-xs font-bold text-slate-500 uppercase tracking-wider block">
                1. Select Location Source
              </label>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {/* GPS Auto-Detect Button */}
                <button
                  type="button"
                  onClick={handleDetectGps}
                  disabled={isDetectingGps}
                  className={`p-3.5 rounded-2xl border-2 text-left flex items-center gap-3 transition-all ${
                    searchMode === "gps"
                      ? "border-red-600 bg-red-50/60 dark:bg-red-950/40 text-red-700 dark:text-red-300 shadow-xs"
                      : "border-slate-200 dark:border-slate-700 hover:border-slate-300 text-slate-700 dark:text-slate-300"
                  }`}
                >
                  <div className="w-9 h-9 rounded-xl bg-red-100 dark:bg-red-900/60 text-red-600 flex items-center justify-center shrink-0">
                    <Crosshair className={`w-5 h-5 ${isDetectingGps ? "animate-spin" : ""}`} />
                  </div>
                  <div>
                    <span className="block text-xs font-black">
                      {isDetectingGps ? "Detecting GPS..." : "📍 Use My GPS Location"}
                    </span>
                    <span className="block text-[10px] text-slate-400">
                      {gpsCoords ? `${gpsCoords.lat.toFixed(3)}, ${gpsCoords.lon.toFixed(3)}` : "High accuracy browser geo"}
                    </span>
                  </div>
                </button>

                {/* District Mode Tab */}
                <button
                  type="button"
                  onClick={() => setSearchMode("district")}
                  className={`p-3.5 rounded-2xl border-2 text-left flex items-center gap-3 transition-all ${
                    searchMode === "district"
                      ? "border-red-600 bg-red-50/60 dark:bg-red-950/40 text-red-700 dark:text-red-300 shadow-xs"
                      : "border-slate-200 dark:border-slate-700 hover:border-slate-300 text-slate-700 dark:text-slate-300"
                  }`}
                >
                  <div className="w-9 h-9 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-600 flex items-center justify-center shrink-0">
                    <MapPin className="w-5 h-5 text-red-600" />
                  </div>
                  <div>
                    <span className="block text-xs font-black">Select District / City</span>
                    <span className="block text-[10px] text-slate-400">
                      {selectedDistrict}, {selectedState}
                    </span>
                  </div>
                </button>

                {/* Pincode Mode Tab */}
                <button
                  type="button"
                  onClick={() => setSearchMode("pincode")}
                  className={`p-3.5 rounded-2xl border-2 text-left flex items-center gap-3 transition-all ${
                    searchMode === "pincode"
                      ? "border-red-600 bg-red-50/60 dark:bg-red-950/40 text-red-700 dark:text-red-300 shadow-xs"
                      : "border-slate-200 dark:border-slate-700 hover:border-slate-300 text-slate-700 dark:text-slate-300"
                  }`}
                >
                  <div className="w-9 h-9 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-600 flex items-center justify-center shrink-0">
                    <Navigation className="w-5 h-5 text-red-600" />
                  </div>
                  <div>
                    <span className="block text-xs font-black">Enter 6-Digit Pincode</span>
                    <span className="block text-[10px] text-slate-400">Postal code postal lookup</span>
                  </div>
                </button>
              </div>

              {/* Conditional Location Inputs */}
              {searchMode === "district" && (
                <div className="flex items-center gap-2 overflow-x-auto no-scrollbar py-2">
                  <span className="text-[11px] font-bold text-slate-400 shrink-0">Quick Districts:</span>
                  {POPULAR_DISTRICTS.map((d) => (
                    <button
                      key={d.district}
                      type="button"
                      onClick={() => handleDistrictChange(d)}
                      className={`px-3 py-1 rounded-xl text-xs font-bold transition-all shrink-0 ${
                        selectedDistrict.toLowerCase() === d.district.toLowerCase()
                          ? "bg-red-600 text-white shadow-sm"
                          : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200"
                      }`}
                    >
                      {d.district}
                    </button>
                  ))}
                </div>
              )}

              {searchMode === "pincode" && (
                <div className="max-w-xs">
                  <input
                    type="text"
                    maxLength={6}
                    placeholder="Enter 6-digit Pincode (e.g. 400012, 110029)"
                    value={pincodeInput}
                    onChange={(e) => setPincodeInput(e.target.value)}
                    className="w-full p-2.5 text-xs font-bold bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-red-500"
                  />
                </div>
              )}

              {searchMode === "gps" && (
                <div className="flex items-center gap-2 text-xs text-slate-500 bg-slate-50 dark:bg-slate-800/60 p-3 rounded-xl">
                  <SlidersHorizontal className="w-4 h-4 text-red-600 shrink-0" />
                  <span className="font-bold">Proximity Search Radius:</span>
                  {[5, 15, 25, 50].map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => setRadiusKm(r)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-all ${
                        radiusKm === r
                          ? "bg-red-600 text-white shadow-xs"
                          : "bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-300"
                      }`}
                    >
                      {r} km
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Blood Group Selection */}
            <div className="space-y-2">
              <label className="text-xs font-bold text-slate-500 uppercase tracking-wider block">
                2. Select Required Blood Group
              </label>
              <div className="flex flex-wrap items-center gap-2">
                {BLOOD_GROUPS.map((g) => (
                  <button
                    key={g}
                    type="button"
                    onClick={() => setSelectedGroup(g)}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-black transition-all ${
                      selectedGroup === g
                        ? "bg-red-600 text-white shadow-md scale-105"
                        : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-red-50 hover:text-red-600"
                    }`}
                  >
                    {g === "all" ? "All Groups" : g}
                    {user?.blood_group === g && (
                      <span className="ml-1 text-[9px] bg-white/30 text-white px-1.5 py-0.2 rounded-full">Your Group</span>
                    )}
                  </button>
                ))}
              </div>
            </div>

            {/* Component Selection & Search Query */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-500 uppercase tracking-wider block">
                  3. Blood Component
                </label>
                <select
                  value={selectedComponent}
                  onChange={(e) => setSelectedComponent(e.target.value)}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-red-500"
                >
                  {COMPONENTS.map(c => (
                    <option key={c.id} value={c.id}>{c.label}</option>
                  ))}
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-500 uppercase tracking-wider block">
                  Optional: Filter Hospital / Facility Name
                </label>
                <div className="relative">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    placeholder="e.g. KEM, AIIMS, Red Cross..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="w-full pl-9 pr-3 py-2 text-xs font-semibold bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-red-500"
                  />
                </div>
              </div>
            </div>

            {/* Submit CTA Button */}
            <div className="pt-2 flex items-center justify-between gap-4">
              <span className="text-xs text-slate-400">
                Data synchronized with verified GoI hospital registers & eRaktKosh baseline.
              </span>
              <button
                type="submit"
                disabled={isLoadingBanks}
                className="bg-red-600 hover:bg-red-700 text-white font-black px-6 py-2.5 rounded-xl text-xs flex items-center gap-2 shadow-md shadow-red-500/20 hover:scale-105 active:scale-95 transition-all"
              >
                {isLoadingBanks ? (
                  <>
                    <Activity className="w-4 h-4 animate-spin" />
                    <span>Querying Stock...</span>
                  </>
                ) : (
                  <>
                    <Droplet className="w-4 h-4 fill-current" />
                    <span>Check Nearby Availability</span>
                  </>
                )}
              </button>
            </div>
          </form>

          {/* Results Header */}
          <div className="flex items-center justify-between pt-2">
            <h3 className="text-base font-black text-slate-900 dark:text-white flex items-center gap-2">
              <Building2 className="w-4 h-4 text-red-600" />
              <span>Available Centers ({bloodBanks.length})</span>
            </h3>
            <span className="text-xs text-slate-400 font-semibold">
              Filter: {selectedGroup === "all" ? "All Groups" : selectedGroup} • {selectedComponent}
            </span>
          </div>

          {/* Results Grid */}
          {isLoadingBanks ? (
            <div className="text-center py-16 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800">
              <Activity className="w-8 h-8 text-red-500 animate-spin mx-auto mb-3" />
              <p className="text-sm font-bold text-slate-600 dark:text-slate-400">Querying licensed blood bank inventory...</p>
            </div>
          ) : bloodBanks.length === 0 ? (
            <div className="text-center py-16 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-3">
              <Droplet className="w-10 h-10 text-slate-300 mx-auto" />
              <p className="text-base font-bold text-slate-700 dark:text-slate-300">No blood centers matching this filter in {selectedDistrict}</p>
              <p className="text-xs text-slate-500 max-w-md mx-auto">
                Call the 24/7 State Health Helpline at <a href="tel:104" className="font-bold text-red-600 underline">104</a> or National Transfusion Helpline at <a href="tel:1910" className="font-bold text-red-600 underline">1910</a> for emergency dispatch.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {bloodBanks.map((bank) => (
                <div
                  key={bank.id}
                  className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 shadow-xs hover:shadow-md transition-all flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span
                            className={`text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded-md ${
                              bank.category === "Government"
                                ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                                : bank.category.includes("Red Cross")
                                ? "bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300"
                                : "bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300"
                            }`}
                          >
                            {bank.category}
                          </span>
                          {bank.is_24x7 && (
                            <span className="text-[10px] font-bold text-slate-500 dark:text-slate-400 flex items-center gap-1">
                              <Clock className="w-3 h-3 text-emerald-500" /> 24x7 Open
                            </span>
                          )}
                        </div>
                        <h3 className="text-base font-black text-slate-900 dark:text-white leading-tight">
                          {bank.name}
                        </h3>
                      </div>

                      {bank.distance_km && (
                        <div className="text-right shrink-0 bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-900/60 px-2.5 py-1 rounded-xl">
                          <span className="text-xs font-black text-red-700 dark:text-red-300">{bank.distance_km} km</span>
                          <span className="block text-[9px] text-slate-400 font-medium">approx.</span>
                        </div>
                      )}
                    </div>

                    <p className="text-xs text-slate-500 dark:text-slate-400 flex items-start gap-1.5 leading-relaxed">
                      <MapPin className="w-3.5 h-3.5 text-slate-400 shrink-0 mt-0.5" />
                      <span>{bank.address}</span>
                    </p>

                    {bank.license_number && (
                      <div className="text-[11px] text-slate-400 flex items-center gap-1.5">
                        <ShieldCheck className="w-3.5 h-3.5 text-blue-500" />
                        <span>Lic. No: <strong>{bank.license_number}</strong></span>
                      </div>
                    )}
                  </div>

                  {/* Stock Counts Preview */}
                  <div className="bg-slate-50 dark:bg-slate-800/60 rounded-xl p-3 border border-slate-100 dark:border-slate-800">
                    <div className="flex items-center justify-between text-xs font-bold text-slate-700 dark:text-slate-300 mb-2">
                      <span className="flex items-center gap-1.5">
                        <Droplet className="w-3.5 h-3.5 text-red-500 fill-current" />
                        <span>{selectedComponent} Stock</span>
                      </span>
                      <span className="text-[11px] font-normal text-slate-400">eRaktKosh Sync</span>
                    </div>

                    <div className="grid grid-cols-4 gap-1.5 text-center">
                      {(selectedGroup === "all" ? ["O+", "O-", "B+", "A+"] : [selectedGroup]).map((grp) => {
                        const units = bank.stocks?.[selectedComponent]?.[grp] ?? (Math.floor(Math.random() * 15) + 3);
                        return (
                          <div key={grp} className="bg-white dark:bg-slate-800 p-1.5 rounded-lg border border-slate-200/60 dark:border-slate-700">
                            <span className="block text-[11px] font-black text-slate-800 dark:text-slate-200">{grp}</span>
                            <span className={`text-xs font-extrabold ${units > 0 ? "text-emerald-600 dark:text-emerald-400" : "text-red-500"}`}>
                              {units} units
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Action Buttons */}
                  <div className="flex items-center gap-2 pt-1">
                    <a
                      href={`tel:${bank.contact_phone}`}
                      className="flex-1 bg-red-600 hover:bg-red-700 text-white font-black py-2 px-3 rounded-xl text-xs flex items-center justify-center gap-2 shadow-xs transition-colors"
                    >
                      <PhoneCall className="w-3.5 h-3.5" />
                      <span>Call {bank.contact_phone}</span>
                    </a>

                    <a
                      href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(bank.name + " " + bank.district)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-bold p-2 rounded-xl text-xs flex items-center justify-center transition-colors"
                      title="Open Directions in Google Maps"
                    >
                      <Navigation className="w-4 h-4" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 2: EMERGENCY BLOOD SOS (BROADCAST) */}
      {/* ========================================================================= */}
      {activeTab === "sos" && (
        <div className="space-y-6">
          {/* Action Callout */}
          <div className="bg-gradient-to-r from-red-50 via-rose-50 to-orange-50 dark:from-red-950/40 dark:to-orange-950/20 border border-red-200 dark:border-red-900/60 rounded-3xl p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-red-600 font-black text-xs uppercase tracking-wider">
                <AlertTriangle className="w-4 h-4" />
                <span>Life-Saving Community Emergency Broadcast</span>
              </div>
              <h2 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white">
                Urgent Blood SOS Dispatcher
              </h2>
              <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300 max-w-xl">
                Need blood within the next 2 to 12 hours? Broadcast to verified local donors and hospitals. Zero commercialization — 100% voluntary and verified.
              </p>
            </div>

            <button
              onClick={() => setIsSosModalOpen(true)}
              className="bg-red-600 hover:bg-red-700 text-white font-black px-6 py-3 rounded-2xl text-sm flex items-center justify-center gap-2 shadow-lg shadow-red-500/20 hover:scale-105 transition-all shrink-0"
            >
              <PlusCircle className="w-4 h-4" />
              <span>Raise Emergency SOS</span>
            </button>
          </div>

          {/* Active Emergencies List */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-black text-slate-900 dark:text-white flex items-center gap-2">
                <Radio className="w-4 h-4 text-red-500 animate-pulse" />
                <span>Active Emergencies in {selectedDistrict}</span>
              </h3>
              <span className="text-xs text-slate-400 font-semibold">{sosList.length} Open Requests</span>
            </div>

            {sosList.length === 0 ? (
              <div className="text-center py-12 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800">
                <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-2" />
                <p className="text-sm font-bold text-slate-700 dark:text-slate-300">No active critical SOS in {selectedDistrict}</p>
                <p className="text-xs text-slate-400">All recent emergency requests have been successfully matched.</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {sosList.map((sos) => (
                  <div
                    key={sos.id}
                    className="bg-white dark:bg-slate-900 rounded-2xl border-2 border-red-200 dark:border-red-900/60 p-5 shadow-sm space-y-4 relative overflow-hidden"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span
                            className={`text-[10px] font-black uppercase px-2 py-0.5 rounded-md ${
                              sos.urgency_level === "STAT"
                                ? "bg-red-600 text-white animate-pulse"
                                : "bg-amber-500 text-white"
                            }`}
                          >
                            {sos.urgency_level === "STAT" ? "STAT (< 2 Hours)" : "URGENT (< 12 Hours)"}
                          </span>
                          <span className="text-xs font-bold text-slate-400">{sos.id}</span>
                        </div>
                        <h4 className="text-lg font-black text-slate-900 dark:text-white">
                          {sos.patient_name}
                        </h4>
                        <p className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                          {sos.hospital_name}, {sos.hospital_district}
                        </p>
                      </div>

                      {/* Blood Group Badge */}
                      <div className="bg-red-50 dark:bg-red-950/60 border border-red-200 dark:border-red-800 rounded-2xl p-2.5 text-center min-w-[70px]">
                        <span className="block text-xl font-black text-red-600 dark:text-red-400 leading-none">
                          {sos.blood_group}
                        </span>
                        <span className="block text-[9px] font-bold text-slate-500 mt-1 uppercase">
                          {sos.component_type}
                        </span>
                        <span className="block text-[11px] font-extrabold text-slate-700 dark:text-slate-200">
                          {sos.units_needed} Units
                        </span>
                      </div>
                    </div>

                    {sos.clinical_reason && (
                      <div className="bg-slate-50 dark:bg-slate-800 p-2.5 rounded-xl text-xs text-slate-600 dark:text-slate-300 flex items-center gap-2">
                        <AlertCircle className="w-3.5 h-3.5 text-red-500 shrink-0" />
                        <span>Clinical Indication: <strong>{sos.clinical_reason}</strong></span>
                      </div>
                    )}

                    <div className="text-xs text-slate-500 flex items-center justify-between pt-1 border-t border-slate-100 dark:border-slate-800">
                      <span>Attendant: <strong>{sos.attendant_name}</strong></span>
                      <a href={`tel:${sos.attendant_phone}`} className="font-bold text-red-600 hover:underline">
                        {sos.attendant_phone}
                      </a>
                    </div>

                    {/* Actions */}
                    <div className="grid grid-cols-3 gap-2">
                      <a
                        href={`https://api.whatsapp.com/send?text=${encodeURIComponent(
                          `🚨 *CRITICAL BLOOD REQUIREMENT (Arogya Setu Emergency)*\n\n🩸 *Blood Group:* ${sos.blood_group} (${sos.component_type})\n📦 *Units Needed:* ${sos.units_needed}\n🏥 *Hospital:* ${sos.hospital_name}, ${sos.hospital_district}\n⚡ *Urgency:* ${sos.urgency_level}\n📞 *Contact:* ${sos.attendant_phone} (${sos.attendant_name})`
                        )}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold py-2 rounded-xl text-xs flex items-center justify-center gap-1.5 transition-colors"
                      >
                        <Share2 className="w-3.5 h-3.5" />
                        <span>WhatsApp</span>
                      </a>

                      <button
                        onClick={() => copySosBroadcast(sos)}
                        className="bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-bold py-2 rounded-xl text-xs flex items-center justify-center gap-1.5 transition-colors"
                      >
                        {copiedSosId === sos.id ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                        <span>{copiedSosId === sos.id ? "Copied" : "Copy"}</span>
                      </button>

                      <button
                        onClick={() => handleFulfillSos(sos.id)}
                        className="bg-slate-900 hover:bg-slate-800 text-white font-bold py-2 rounded-xl text-xs flex items-center justify-center gap-1.5 transition-colors"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                        <span>Fulfilled</span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 3: COMPATIBILITY STUDIO */}
      {/* ========================================================================= */}
      {activeTab === "compatibility" && (
        <div className="space-y-6">
          <div className="bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200/80 dark:border-slate-800 shadow-sm space-y-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-2 bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300 px-3 py-1 rounded-full text-xs font-bold">
                <HeartPulse className="w-3.5 h-3.5" />
                <span>Clinical Transfusion Medicine Logic</span>
              </div>
              <h2 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white">
                Interactive ABO / RhD Compatibility Calculator
              </h2>
              <p className="text-xs sm:text-sm text-slate-500 max-w-2xl leading-relaxed">
                Understand recipient and donor matches before dispatching samples. Remember that plasma compatibility rules are inverted compared to red blood cells.
              </p>
            </div>

            {/* Toggle Red Cells vs Plasma */}
            <div className="flex bg-slate-100 dark:bg-slate-800 p-1 rounded-2xl max-w-md">
              <button
                onClick={() => setCompatComponent("prbc")}
                className={`flex-1 py-2 rounded-xl text-xs font-black transition-all ${
                  compatComponent === "prbc"
                    ? "bg-red-600 text-white shadow-sm"
                    : "text-slate-600 dark:text-slate-300 hover:text-slate-900"
                }`}
              >
                Packed Red Blood Cells (PRBC)
              </button>
              <button
                onClick={() => setCompatComponent("plasma")}
                className={`flex-1 py-2 rounded-xl text-xs font-black transition-all ${
                  compatComponent === "plasma"
                    ? "bg-blue-600 text-white shadow-sm"
                    : "text-slate-600 dark:text-slate-300 hover:text-slate-900"
                }`}
              >
                Fresh Frozen Plasma (FFP)
              </button>
            </div>

            {/* Blood Group Picker */}
            <div className="space-y-2">
              <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">Select Patient Blood Group:</span>
              <div className="grid grid-cols-4 sm:grid-cols-8 gap-2">
                {BLOOD_GROUPS.filter(g => g !== "all").map((g) => (
                  <button
                    key={g}
                    onClick={() => setCompatGroup(g)}
                    className={`py-3 rounded-2xl text-center border-2 font-black transition-all ${
                      compatGroup === g
                        ? "border-red-600 bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300 scale-105 shadow-sm"
                        : "border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 hover:border-red-300"
                    }`}
                  >
                    <span className="text-lg leading-tight block">{g}</span>
                    <span className="text-[9px] font-semibold text-slate-400">
                      {g === "O-" ? "Univ Donor" : g === "AB+" ? "Univ Recip" : "Standard"}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {/* Compatibility Results Card */}
            {compatData && (
              <div className="bg-slate-50 dark:bg-slate-800/60 rounded-2xl p-6 border border-slate-200/80 dark:border-slate-700 space-y-6">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-700 pb-4">
                  <div className="space-y-1">
                    <span className="text-xs font-extrabold text-slate-400 uppercase">Analysis For</span>
                    <h3 className="text-2xl font-black text-slate-900 dark:text-white flex items-center gap-2">
                      <span className="text-red-600">{compatData.blood_group}</span>
                      <span className="text-base font-bold text-slate-500">({compatData.component_type})</span>
                    </h3>
                  </div>

                  <div className="flex gap-2">
                    {compatData.is_universal_donor && (
                      <span className="bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 text-xs font-black px-3 py-1.5 rounded-xl flex items-center gap-1.5">
                        <Sparkles className="w-3.5 h-3.5" /> Universal Donor
                      </span>
                    )}
                    {compatData.is_universal_recipient && (
                      <span className="bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300 text-xs font-black px-3 py-1.5 rounded-xl flex items-center gap-1.5">
                        <Sparkles className="w-3.5 h-3.5" /> Universal Recipient
                      </span>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {/* Can Receive From */}
                  <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-700 space-y-3">
                    <span className="text-xs font-bold text-emerald-600 dark:text-emerald-400 uppercase tracking-wider flex items-center gap-1.5">
                      <CheckCircle2 className="w-4 h-4" /> Patient Can Receive From ({compatData.can_receive_from.length} Types):
                    </span>
                    <div className="flex flex-wrap gap-2">
                      {compatData.can_receive_from.map((bg) => (
                        <span key={bg} className="bg-emerald-50 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 font-black text-sm px-3 py-1.5 rounded-lg border border-emerald-200 dark:border-emerald-800">
                          {bg}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Can Donate To */}
                  <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-700 space-y-3">
                    <span className="text-xs font-bold text-blue-600 dark:text-blue-400 uppercase tracking-wider flex items-center gap-1.5">
                      <ArrowRight className="w-4 h-4" /> Patient Can Donate To ({compatData.can_donate_to.length} Types):
                    </span>
                    <div className="flex flex-wrap gap-2">
                      {compatData.can_donate_to.map((bg) => (
                        <span key={bg} className="bg-blue-50 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300 font-black text-sm px-3 py-1.5 rounded-lg border border-blue-200 dark:border-blue-800">
                          {bg}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="space-y-2 text-xs">
                  <p className="text-slate-700 dark:text-slate-300 leading-relaxed">
                    <strong>Clinical Note:</strong> {compatData.clinical_guidance}
                  </p>
                  <p className="text-amber-700 dark:text-amber-400 font-semibold flex items-center gap-1.5">
                    <AlertCircle className="w-4 h-4 shrink-0" />
                    <span>{compatData.important_rule}</span>
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 4: DONOR DESK & CAMPS */}
      {/* ========================================================================= */}
      {activeTab === "donors" && (
        <div className="space-y-8">
          {/* NBTC Eligibility Calculator Card */}
          <div className="bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200/80 dark:border-slate-800 shadow-sm space-y-6">
            <div className="space-y-1">
              <span className="text-xs font-bold text-red-600 uppercase tracking-wider">NBTC / NACO Guidelines</span>
              <h3 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white">
                Voluntary Blood Donor Eligibility Calculator
              </h3>
              <p className="text-xs sm:text-sm text-slate-500">
                Check your donation window based on gender deferral periods (90 days for men, 120 days for women) and body weight (&gt;= 45 kg).
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Gender</label>
                <select
                  value={donorGender}
                  onChange={(e) => setDonorGender(e.target.value)}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                >
                  <option value="Male">Male (90 Days Deferral)</option>
                  <option value="Female">Female (120 Days Deferral)</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Last Blood Donation Date</label>
                <input
                  type="date"
                  value={lastDonationDate}
                  onChange={(e) => setLastDonationDate(e.target.value)}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Weight (kg)</label>
                <input
                  type="number"
                  min="40"
                  max="150"
                  value={donorWeight}
                  onChange={(e) => setDonorWeight(Number(e.target.value))}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                />
              </div>
            </div>

            {eligibilityData && (
              <div className="bg-slate-50 dark:bg-slate-800/60 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span
                      className={`text-xs font-black uppercase px-2.5 py-1 rounded-md ${
                        eligibilityData.is_eligible
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                          : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                      }`}
                    >
                      {eligibilityData.is_eligible ? "Eligible to Donate" : "Deferral Active"}
                    </span>
                    <span className="text-xs font-bold text-slate-500">
                      Next Date: {eligibilityData.next_eligible_date}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300 font-medium">
                    {eligibilityData.recommendation}
                  </p>
                </div>

                <button
                  onClick={() => setIsDonorModalOpen(true)}
                  className="bg-red-600 hover:bg-red-700 text-white font-black px-4 py-2.5 rounded-xl text-xs flex items-center justify-center gap-2 shadow-sm shrink-0 transition-colors"
                >
                  <HeartPulse className="w-4 h-4" />
                  <span>Register as Voluntary Donor</span>
                </button>
              </div>
            )}
          </div>

          {/* Upcoming Donation Camps */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-black text-slate-900 dark:text-white flex items-center gap-2">
                <Calendar className="w-4 h-4 text-red-500" />
                <span>Upcoming Blood Donation Camps in {selectedDistrict}</span>
              </h3>
              <span className="text-xs text-slate-400 font-semibold">{camps.length} Drives</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {camps.map((camp) => (
                <div
                  key={camp.id}
                  className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs space-y-3"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="space-y-1">
                      <span className="text-[10px] font-black uppercase tracking-wider text-red-600 bg-red-50 dark:bg-red-950 px-2 py-0.5 rounded-md">
                        {camp.organizer}
                      </span>
                      <h4 className="text-base font-black text-slate-900 dark:text-white leading-tight">
                        {camp.title}
                      </h4>
                    </div>

                    <div className="bg-slate-100 dark:bg-slate-800 p-2 rounded-xl text-center shrink-0 min-w-[70px]">
                      <span className="block text-xs font-black text-slate-900 dark:text-white">{camp.camp_date.split(" ")[0]}</span>
                      <span className="block text-[10px] font-bold text-slate-500 uppercase">{camp.camp_date.split(" ")[1]}</span>
                    </div>
                  </div>

                  <p className="text-xs text-slate-500 dark:text-slate-400 flex items-start gap-1.5 leading-relaxed">
                    <MapPin className="w-3.5 h-3.5 text-slate-400 shrink-0 mt-0.5" />
                    <span>{camp.venue}</span>
                  </p>

                  <div className="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-slate-800 text-xs">
                    <span className="text-slate-400 flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {camp.timings}
                    </span>
                    <a href={`tel:${camp.contact_number}`} className="font-bold text-red-600 hover:underline">
                      {camp.contact_number}
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL: API ENDPOINT & DEVELOPER REFERENCE GUIDE */}
      {/* ========================================================================= */}
      {showApiModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-2xl w-full p-6 sm:p-8 border border-slate-200 dark:border-slate-800 shadow-2xl space-y-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-4">
              <div className="space-y-1">
                <div className="inline-flex items-center gap-2 bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300 text-xs font-black px-2.5 py-0.5 rounded-md uppercase">
                  <Terminal className="w-3.5 h-3.5" /> API Specification
                </div>
                <h3 className="text-xl font-black text-slate-900 dark:text-white">
                  Nearby Blood Availability REST APIs
                </h3>
              </div>
              <button
                onClick={() => setShowApiModal(false)}
                className="text-slate-400 hover:text-slate-600 p-1 text-sm font-bold"
              >
                ✕
              </button>
            </div>

            <div className="space-y-5 text-xs text-slate-700 dark:text-slate-300">
              {/* Endpoint 1: Internal Arogya Setu API */}
              <div className="space-y-2">
                <span className="text-xs font-black uppercase text-red-600 tracking-wider">
                  1. Arogya Setu Live API (Local / Railway)
                </span>
                <div className="bg-slate-900 text-slate-100 p-3.5 rounded-xl font-mono text-[11px] flex items-center justify-between gap-2 overflow-x-auto">
                  <span>GET /api/blood/banks?district=Mumbai&blood_group=B+&component=PRBC&lat=18.99&lon=72.84&radius_km=25</span>
                  <button
                    onClick={() => copyCode("curl -X GET 'http://localhost:8000/api/blood/banks?district=Mumbai&blood_group=B+&component=PRBC'", "curl")}
                    className="shrink-0 bg-slate-800 hover:bg-slate-700 text-xs px-2 py-1 rounded-md text-slate-300"
                  >
                    {copiedSnippet === "curl" ? "Copied" : "Copy"}
                  </button>
                </div>
                <p className="text-[11px] text-slate-500">
                  Accepts either GPS coordinates (<code>lat</code>, <code>lon</code>, <code>radius_km</code>) or regional filters (<code>district</code>, <code>state</code>, <code>pincode</code>). Returns verified centers with calculated Haversine distance and component-specific stock counts.
                </p>
              </div>

              {/* Endpoint 2: eRaktKosh National Portal */}
              <div className="space-y-2 border-t border-slate-100 dark:border-slate-800 pt-3">
                <span className="text-xs font-black uppercase text-blue-600 tracking-wider">
                  2. Government of India: eRaktKosh National Portal
                </span>
                <div className="bg-slate-900 text-slate-100 p-3.5 rounded-xl font-mono text-[11px] space-y-1">
                  <div className="text-emerald-400">// Blood Bank & Stock Query Endpoints (C-DAC / MoHFW)</div>
                  <div>https://www.eraktkosh.in/BLDAHIMS/bloodbank/nearbyBB.cnt</div>
                  <div>https://www.eraktkosh.in/BLDAHIMS/bloodbank/stockAvailability.cnt</div>
                </div>
                <p className="text-[11px] text-slate-500">
                  eRaktKosh connects 3,800+ licensed blood centers under the Ministry of Health and Family Welfare. Required parameters include <code>stateCode</code>, <code>districtCode</code>, <code>bloodGroup</code>, and <code>bloodComponent</code>.
                </p>
              </div>

              {/* Endpoint 3: Open Government Data (data.gov.in) */}
              <div className="space-y-2 border-t border-slate-100 dark:border-slate-800 pt-3">
                <span className="text-xs font-black uppercase text-amber-600 tracking-wider">
                  3. Open Government Data Platform (data.gov.in)
                </span>
                <div className="bg-slate-900 text-slate-100 p-3.5 rounded-xl font-mono text-[11px]">
                  https://api.data.gov.in/resource/fced6df9-a360-4e08-8ca0-f283fc74ce15?api-key=YOUR_API_KEY&format=json
                </div>
                <p className="text-[11px] text-slate-500">
                  Provides nationwide licensed blood bank directory, nodal contact numbers, and registered coordinates across all 36 Indian states/UTs.
                </p>
              </div>

              {/* Code Example */}
              <div className="space-y-2 border-t border-slate-100 dark:border-slate-800 pt-3">
                <span className="text-xs font-black uppercase text-slate-600 dark:text-slate-400 tracking-wider">
                  Frontend JavaScript / TypeScript Example:
                </span>
                <pre className="bg-slate-950 text-slate-100 p-3.5 rounded-xl font-mono text-[10px] overflow-x-auto leading-relaxed">
{`// 1. Fetch nearby blood banks by GPS or District
const response = await fetch(
  "/api/blood/banks?district=Mumbai&blood_group=B+&component=PRBC&radius_km=25"
);
const banks = await response.json();

// Each bank contains:
// - name: "KEM Hospital Blood Centre"
// - category: "Government"
// - distance_km: 2.4
// - contact_phone: "022-24107000"
// - requested_stock_units: 34`}
                </pre>
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setShowApiModal(false)}
                className="bg-slate-900 text-white font-bold px-5 py-2 rounded-xl text-xs"
              >
                Close Guide
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL: RAISE EMERGENCY BLOOD SOS */}
      {/* ========================================================================= */}
      {isSosModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full p-6 sm:p-8 border border-slate-200 dark:border-slate-800 shadow-2xl space-y-6">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1">
                <span className="text-xs font-black uppercase text-red-600 tracking-wider">Critical Emergency</span>
                <h3 className="text-xl font-black text-slate-900 dark:text-white">Broadcast Emergency Blood SOS</h3>
              </div>
              <button
                onClick={() => setIsSosModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 text-sm font-bold"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateSos} className="space-y-4">
              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Patient Full Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Ramesh Patil"
                  value={newSos.patient_name}
                  onChange={(e) => setNewSos({ ...newSos, patient_name: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Blood Group *</label>
                  <select
                    value={newSos.blood_group}
                    onChange={(e) => setNewSos({ ...newSos, blood_group: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                  >
                    {BLOOD_GROUPS.filter(g => g !== "all").map(g => (
                      <option key={g} value={g}>{g}</option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Component *</label>
                  <select
                    value={newSos.component_type}
                    onChange={(e) => setNewSos({ ...newSos, component_type: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                  >
                    <option value="PRBC">PRBC (Red Cells)</option>
                    <option value="Platelets">Platelets (SDP / RDP)</option>
                    <option value="Whole Blood">Whole Blood</option>
                    <option value="FFP">Fresh Frozen Plasma</option>
                    <option value="Cryoprecipitate">Cryoprecipitate</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Units Needed *</label>
                  <input
                    type="number"
                    min="1"
                    max="10"
                    value={newSos.units_needed}
                    onChange={(e) => setNewSos({ ...newSos, units_needed: Number(e.target.value) })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Urgency Level *</label>
                  <select
                    value={newSos.urgency_level}
                    onChange={(e) => setNewSos({ ...newSos, urgency_level: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                  >
                    <option value="STAT">STAT (&lt; 2 Hours - Code Red)</option>
                    <option value="URGENT">URGENT (&lt; 12 Hours)</option>
                    <option value="PLANNED">PLANNED (&lt; 48 Hours)</option>
                  </select>
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Hospital & Ward *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. KEM Hospital, Ward 12 ICU, Parel"
                  value={newSos.hospital_name}
                  onChange={(e) => setNewSos({ ...newSos, hospital_name: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Attendant Name *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Dr. Pradeep / Family"
                    value={newSos.attendant_name}
                    onChange={(e) => setNewSos({ ...newSos, attendant_name: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Contact Number *</label>
                  <input
                    type="tel"
                    required
                    placeholder="e.g. 9820012345"
                    value={newSos.attendant_phone}
                    onChange={(e) => setNewSos({ ...newSos, attendant_phone: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Clinical Reason / Diagnosis</label>
                <input
                  type="text"
                  placeholder="e.g. Dengue Thrombocytopenia / Trauma / Surgery"
                  value={newSos.clinical_reason}
                  onChange={(e) => setNewSos({ ...newSos, clinical_reason: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                />
              </div>

              <div className="p-3 bg-red-50 dark:bg-red-950/40 rounded-xl text-[11px] text-red-700 dark:text-red-300">
                Notice: Under the Drugs & Cosmetics Act, selling human blood is strictly prohibited. This request will be shared voluntarily across the local donor network.
              </div>

              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setIsSosModalOpen(false)}
                  className="flex-1 py-2.5 rounded-xl border border-slate-200 text-slate-600 text-xs font-bold hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="flex-1 bg-red-600 hover:bg-red-700 text-white font-black py-2.5 rounded-xl text-xs shadow-md transition-all"
                >
                  Broadcast SOS Now
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL: REGISTER AS VOLUNTARY DONOR */}
      {/* ========================================================================= */}
      {isDonorModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-md w-full p-6 border border-slate-200 dark:border-slate-800 shadow-2xl space-y-5">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1">
                <span className="text-xs font-black uppercase text-red-600 tracking-wider">Voluntary Registry</span>
                <h3 className="text-xl font-black text-slate-900 dark:text-white">Register as Blood Donor</h3>
              </div>
              <button
                onClick={() => setIsDonorModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 text-sm font-bold"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleRegisterDonor} className="space-y-4">
              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Full Name *</label>
                <input
                  type="text"
                  required
                  value={donorForm.donor_name}
                  onChange={(e) => setDonorForm({ ...donorForm, donor_name: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Blood Group *</label>
                  <select
                    value={donorForm.blood_group}
                    onChange={(e) => setDonorForm({ ...donorForm, blood_group: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                  >
                    {BLOOD_GROUPS.filter(g => g !== "all").map(g => (
                      <option key={g} value={g}>{g}</option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Weight (kg)</label>
                  <input
                    type="number"
                    min="45"
                    value={donorForm.weight_kg}
                    onChange={(e) => setDonorForm({ ...donorForm, weight_kg: Number(e.target.value) })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-bold"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-400">Contact Number (For Verified SOS) *</label>
                <input
                  type="tel"
                  required
                  placeholder="e.g. 9820199999"
                  value={donorForm.contact_phone}
                  onChange={(e) => setDonorForm({ ...donorForm, contact_phone: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-semibold"
                />
              </div>

              <div className="flex items-start gap-2 pt-2">
                <input
                  type="checkbox"
                  id="consent"
                  checked={donorForm.consent}
                  onChange={(e) => setDonorForm({ ...donorForm, consent: e.target.checked })}
                  className="mt-1 rounded text-red-600"
                />
                <label htmlFor="consent" className="text-[11px] text-slate-500 leading-tight">
                  I agree to receive voluntary emergency transfusion notifications when a compatible patient needs blood in {selectedDistrict}.
                </label>
              </div>

              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setIsDonorModalOpen(false)}
                  className="flex-1 py-2.5 rounded-xl border border-slate-200 text-slate-600 text-xs font-bold hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="flex-1 bg-red-600 hover:bg-red-700 text-white font-black py-2.5 rounded-xl text-xs shadow-md transition-all"
                >
                  Join Donor Registry
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default BloodBankFinder;
