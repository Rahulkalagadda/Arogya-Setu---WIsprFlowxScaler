import React, { useState, useEffect } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import {
  Mail,
  Lock,
  ArrowRight,
  Loader2,
  ShieldCheck,
  Sparkles,
  ChevronLeft,
  Eye,
  EyeOff,
  Activity,
  FileCheck2,
} from "lucide-react";
import { toast } from "sonner";

/** Official Google 4-Color Vector Icon. */
const GoogleIcon = ({ className = "w-5 h-5" }: { className?: string }) => (
  <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
    <path
      fill="#4285F4"
      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
    />
    <path
      fill="#34A853"
      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
    />
    <path
      fill="#FBBC05"
      d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
    />
    <path
      fill="#EA4335"
      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
    />
  </svg>
);

const CLINICAL_PILLARS = [
  {
    title: "Continuous Vital Telemetry",
    desc: "Automated tracking for BP, Fasting Sugar, SpO2, and resting sinus heart rate.",
    icon: Activity,
  },
  {
    title: "Zero-Loss Health Vault",
    desc: "Encrypted storage for lab reports, radiology scans, and verified prescriptions.",
    icon: FileCheck2,
  },
  {
    title: "Ayushman ABHA Sovereign Pass",
    desc: "14-digit national health identity with granular patient consent controls.",
    icon: ShieldCheck,
  },
];

const COMMUNITY_AVATARS = [
  "https://api.dicebear.com/7.x/adventurer/svg?seed=Aarav&backgroundColor=d8f3dc",
  "https://api.dicebear.com/7.x/adventurer/svg?seed=Ananya&backgroundColor=e2ece9",
  "https://api.dicebear.com/7.x/bottts/svg?seed=ArogyaCare&backgroundColor=cdeae5",
  "https://api.dicebear.com/7.x/adventurer/svg?seed=Priya&backgroundColor=e9f5f2",
];

interface LocationState {
  from?: { pathname?: string };
}

const Login: React.FC = () => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);

  const { login, loginWithGoogle, isAuthenticated, user, isLoading } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const getRedirectTarget = () => {
    const from = (location.state as LocationState | null)?.from?.pathname;
    return from && from !== "/login" && from !== "/signup" ? from : "/dashboard";
  };

  useEffect(() => {
    document.title = "Patient Sign-In | Arogya Setu";
  }, []);

  useEffect(() => {
    if (isAuthenticated || user) {
      navigate(getRedirectTarget(), { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated, user, navigate, location]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) {
      toast.error("Please provide both email and password.");
      return;
    }
    try {
      await login(email, password);
      navigate(getRedirectTarget(), { replace: true });
    } catch {
      // Error toasted in auth service
    }
  };

  const handleGoogleLogin = async () => {
    setIsGoogleLoading(true);
    try {
      await loginWithGoogle();
    } catch (err: unknown) {
      setIsGoogleLoading(false);
      const message = err instanceof Error ? err.message : "";
      if (message.includes("provider is not enabled")) {
        toast.error("Google Auth is pending configuration in your Supabase dashboard.", {
          description: "Enable Google provider under Authentication -> Providers in Supabase.",
          duration: 6000,
        });
      }
    }
  };

  const handleOneClickLogin = async () => {
    const demoEmail = "rahul@sevasetu.in";
    const demoPassword = "Rahul@123";
    setEmail(demoEmail);
    setPassword(demoPassword);
    try {
      await login(demoEmail, demoPassword);
      navigate(getRedirectTarget(), { replace: true });
    } catch {
      // Error toasted in auth service
    }
  };

  return (
    <div className="min-h-screen bg-[#FAFCFB] flex flex-col lg:flex-row relative overflow-hidden text-[#0F172A] font-sans antialiased">
      {/* Subtle ambient glow */}
      <div className="absolute top-0 right-0 w-[520px] h-[520px] bg-[#146C63]/5 rounded-full blur-[130px] pointer-events-none" />
      <div className="absolute bottom-0 left-0 w-[480px] h-[480px] bg-[#10B981]/5 rounded-full blur-[130px] pointer-events-none" />

      {/* Left Clinical Showcase Column (Desktop) */}
      <aside className="hidden lg:flex lg:w-5/12 bg-white border-r border-[#E6EEEC] p-10 xl:p-12 flex-col justify-between relative">
        <div>
          {/* Back Link */}
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-[#DCE6E3] bg-[#FAFCFB] text-[#475569] hover:text-[#0F172A] hover:border-[#C5D8D3] text-xs font-semibold transition-all mb-10"
          >
            <ChevronLeft className="w-4 h-4" />
            <span>Return to Public Portal</span>
          </Link>

          {/* Logo & Brand Identity */}
          <div className="flex items-center gap-3.5 mb-8">
            <img
              src="/app-icon.png"
              alt="Arogya Setu"
              className="w-11 h-11 rounded-xl object-contain shadow-sm shrink-0"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="font-headline text-xl font-bold tracking-tight text-[#0F172A]">Arogya Setu</span>
                <span className="text-[10px] font-bold uppercase tracking-[0.12em] px-2.5 py-0.5 rounded-full bg-[#EBF7F5] text-[#146C63] border border-[#D4EAE5]">
                  ABDM Verified
                </span>
              </div>
              <p className="text-xs text-[#64748B] font-medium mt-0.5">Voice-First Healthcare Access</p>
            </div>
          </div>

          {/* Headline */}
          <div className="space-y-3 mb-9">
            <h1 className="font-headline text-3xl font-extrabold tracking-tight text-[#0F172A] leading-[1.18]">
              Unified Clinical <br />
              <span className="text-[#146C63]">Command &amp; Telemetry</span>
            </h1>
            <p className="text-sm text-[#52606D] leading-relaxed max-w-md">
              Securely access your longitudinal biomarkers, Ayushman Bharat health records, and multilingual AI clinical
              triage.
            </p>
          </div>

          {/* Clinical Pillars */}
          <div className="space-y-3">
            {CLINICAL_PILLARS.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <div
                  key={pillar.title}
                  className="p-4 rounded-2xl border border-[#E6EEEC] bg-[#FAFCFB] hover:border-[#CBE5DF] transition-colors flex items-start gap-3.5"
                >
                  <div className="w-9 h-9 rounded-xl bg-[#EBF7F5] text-[#146C63] flex items-center justify-center shrink-0 mt-0.5">
                    <Icon className="w-4 h-4" />
                  </div>
                  <div>
                    <h2 className="text-xs font-bold text-[#0F172A] uppercase tracking-[0.06em]">{pillar.title}</h2>
                    <p className="text-xs text-[#52606D] mt-1 leading-relaxed">{pillar.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Community Trust Footer */}
        <div className="pt-7 mt-8 border-t border-[#EFF4F2] flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex -space-x-2.5">
              {COMMUNITY_AVATARS.map((avatar, idx) => (
                <img
                  key={idx}
                  src={avatar}
                  alt="Verified Member"
                  className="w-8 h-8 rounded-full border-2 border-white bg-[#EBF7F5] shadow-sm"
                />
              ))}
            </div>
            <div>
              <p className="text-xs font-bold text-[#0F172A]">40,000+ Citizens</p>
              <p className="text-[11px] text-[#64748B] font-medium">Trained on verified clinical guidelines</p>
            </div>
          </div>

          <div className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[#146C63] bg-[#EBF7F5] px-2.5 py-1 rounded-full border border-[#CBE5DF] shrink-0">
            <span className="w-1.5 h-1.5 rounded-full bg-[#10B981] animate-pulse" />
            <span>Live Portal</span>
          </div>
        </div>
      </aside>

      {/* Right Sign-In Form Column */}
      <main className="flex-1 flex items-center justify-center p-6 sm:p-10 lg:p-12 overflow-y-auto relative z-10">
        <div className="w-full max-w-md space-y-6">
          {/* Mobile Back & Brand */}
          <div className="lg:hidden flex items-center justify-between pb-2">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#475569] hover:text-[#0F172A]"
            >
              <ChevronLeft className="w-4 h-4" />
              <span>Home</span>
            </Link>
            <div className="flex items-center gap-2">
              <img src="/app-icon.png" alt="Arogya Setu" className="w-7 h-7 rounded-lg object-contain shadow-sm" />
              <span className="font-headline font-bold text-[#0F172A] text-sm">Arogya Setu</span>
            </div>
          </div>

          {/* Form Header */}
          <div className="space-y-1.5">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#146C63]">Arogya Setu Portal</p>
            <h2 className="font-headline text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F172A]">
              Patient Sign-In
            </h2>
            <p className="text-xs sm:text-sm text-[#52606D]">
              Enter your credentials to access your longitudinal health record.
            </p>
          </div>

          {/* 1-Click Demo Access Card */}
          <div className="bg-[#EBF7F5] border border-[#CBE5DF] rounded-2xl p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-[0.1em] text-[#146C63] bg-white px-2 py-0.5 rounded-md border border-[#D4EAE5]">
                    <Sparkles className="w-3 h-3 text-[#146C63]" />
                    Demo Patient Access
                  </span>
                  <span className="text-[11px] font-semibold text-[#334155]">Rahul Sharma (21, O+)</span>
                </div>
                <p className="text-xs text-[#4A5D5A] leading-relaxed">
                  Instant evaluation with pre-populated telemetry, vitals, and ABHA pass.
                </p>
              </div>
              <button
                type="button"
                onClick={handleOneClickLogin}
                disabled={isLoading}
                className="shrink-0 px-3.5 py-2 rounded-[10px] bg-[#146C63] hover:bg-[#0F5951] active:scale-[0.98] text-white font-semibold text-xs shadow-sm transition-all flex items-center gap-1.5 cursor-pointer"
              >
                {isLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : "1-Click Sign In"}
              </button>
            </div>
          </div>

          {/* Google Authentication Button */}
          <button
            type="button"
            onClick={handleGoogleLogin}
            disabled={isGoogleLoading || isLoading}
            className="w-full h-12 bg-white hover:bg-[#F4F9F8] active:bg-[#EBF7F5] text-[#0F172A] font-semibold text-sm rounded-xl border border-[#DCE6E3] shadow-sm transition-all flex items-center justify-center gap-3 active:scale-[0.99] cursor-pointer"
          >
            {isGoogleLoading ? (
              <Loader2 className="w-5 h-5 animate-spin text-[#146C63]" />
            ) : (
              <>
                <GoogleIcon className="w-5 h-5" />
                <span>Continue with Google</span>
              </>
            )}
          </button>

          {/* Divider */}
          <div className="relative flex items-center justify-center">
            <div className="border-t border-[#E4ECE9] w-full" />
            <span className="bg-[#FAFCFB] px-3 text-[11px] font-bold uppercase tracking-[0.12em] text-[#64748B] shrink-0">
              or sign in with email
            </span>
          </div>

          {/* Email / Password Form */}
          <form onSubmit={handleLogin} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-[11px] font-bold uppercase tracking-[0.08em] text-[#475569] flex items-center gap-1.5">
                <Mail className="w-3.5 h-3.5 text-[#146C63]" />
                <span>Email Address</span>
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="e.g. name@arogyasetu.in"
                className="w-full h-11 px-3.5 rounded-xl border border-[#DCE6E3] bg-white text-sm font-medium text-[#0F172A] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#146C63]/15 focus:border-[#146C63] transition-all shadow-sm"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label className="text-[11px] font-bold uppercase tracking-[0.08em] text-[#475569] flex items-center gap-1.5">
                  <Lock className="w-3.5 h-3.5 text-[#146C63]" />
                  <span>Password</span>
                </label>
                <button
                  type="button"
                  onClick={() =>
                    toast.info("Password Reset", {
                      description: "For demo accounts, use Rahul@123 or reset via Supabase console.",
                    })
                  }
                  className="text-xs font-semibold text-[#146C63] hover:text-[#0F5951] hover:underline cursor-pointer"
                >
                  Forgot password?
                </button>
              </div>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full h-11 pl-3.5 pr-10 rounded-xl border border-[#DCE6E3] bg-white text-sm font-medium text-[#0F172A] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#146C63]/15 focus:border-[#146C63] transition-all shadow-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[#64748B] hover:text-[#0F172A] transition-colors p-0.5 cursor-pointer"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full h-12 bg-[#146C63] hover:bg-[#0F5951] active:scale-[0.99] text-white rounded-xl font-semibold text-sm shadow-sm transition-all flex items-center justify-center gap-2 cursor-pointer mt-2"
            >
              {isLoading ? (
                <Loader2 className="w-5 h-5 animate-spin text-white" />
              ) : (
                <>
                  <span>Sign In to Health Portal</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </form>

          {/* Registration Redirect Link */}
          <div className="pt-2 text-center">
            <p className="text-xs text-[#52606D] font-medium">
              Don&apos;t have a registered clinical profile?{" "}
              <Link to="/signup" className="text-[#146C63] hover:text-[#0F5951] font-semibold hover:underline">
                Create Account
              </Link>
            </p>
          </div>

          {/* Compliance & Security Strip */}
          <div className="pt-4 border-t border-[#E6EEEC] flex items-center justify-center gap-2 text-[#64748B] text-[11px] font-medium">
            <ShieldCheck className="w-3.5 h-3.5 text-[#146C63] shrink-0" />
            <span>256-bit AES Encryption • ABDM M1/M2/M3 Compliant</span>
          </div>
        </div>
      </main>
    </div>
  );
};

export default Login;
