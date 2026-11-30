import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Mic,
  ArrowRight,
  CheckCircle2,
  ShieldCheck,
  Globe,
  Calendar,
  Building2,
  Volume2,
  Menu,
  X,
  ChevronDown,
  Users,
  Lock,
  AlertTriangle,
  FileText,
  AudioLines,
} from 'lucide-react';

type LangCode = 'en' | 'mr' | 'hi';

const LANG_OPTIONS: { code: LangCode; label: string; native: string }[] = [
  { code: 'mr', label: 'Marathi', native: 'मराठी' },
  { code: 'hi', label: 'Hindi', native: 'हिंदी' },
  { code: 'en', label: 'English', native: 'English' },
];

const COPY: Record<
  LangCode,
  {
    descriptor: string;
    nav: { how: string; features: string; about: string; cta: string };
    hero: {
      eyebrow: string;
      line1: string;
      line2Prefix: string;
      line2Accent: string;
      desc: string;
      primaryCta: string;
      secondaryCta: string;
      trust: string;
      liveLabel: string;
      langTag: string;
      sampleQuote: string;
      summaryReady: string;
      summaryDetail: string;
    };
    how: {
      eyebrow: string;
      heading: string;
      sub: string;
      steps: { step: string; title: string; desc: string }[];
    };
    features: {
      eyebrow: string;
      heading: string;
      sub: string;
      items: { tag: string; title: string; desc: string }[];
    };
    access: {
      eyebrow: string;
      heading: string;
      desc: string;
      cta: string;
      pathwayTitle: string;
      pathwaySubtitle: string;
      pathwaySteps: { title: string; sub: string }[];
      pathwayFooter: string;
    };
    trust: {
      eyebrow: string;
      heading: string;
      sub: string;
      points: string[];
    };
    finalCta: {
      heading: string;
      desc: string;
      cta: string;
    };
    footer: {
      desc: string;
      navTitle: string;
      startTitle: string;
      disclaimer: string;
    };
  }
> = {
  en: {
    descriptor: 'Voice-first healthcare access',
    nav: {
      how: 'How it works',
      features: 'Features',
      about: 'About',
      cta: 'Start Talking',
    },
    hero: {
      eyebrow: 'HEALTHCARE, IN YOUR LANGUAGE',
      line1: 'Your health conversation',
      line2Prefix: 'starts ',
      line2Accent: 'with your voice.',
      desc: 'Describe how you feel in Marathi, Hindi or English. SevaSetu Awaaz helps you share your concerns, understand the next steps and access healthcare services through a simple voice-first experience.',
      primaryCta: 'Start a Conversation',
      secondaryCta: 'Explore Healthcare Services',
      trust: 'Marathi · हिंदी · English',
      liveLabel: 'Live listening',
      langTag: 'मराठी · हिंदी · EN',
      sampleQuote: '“I have had a mild fever and body ache since yesterday evening…”',
      summaryReady: 'Summary ready',
      summaryDetail: 'Symptoms & duration organized for review',
    },
    how: {
      eyebrow: 'HOW IT WORKS',
      heading: 'Three calm steps from voice to care',
      sub: 'Move from speaking naturally to exploring healthcare services at your own pace.',
      steps: [
        {
          step: '01',
          title: 'Speak Naturally',
          desc: 'Share your health concern in your preferred language.',
        },
        {
          step: '02',
          title: 'Review Your Summary',
          desc: 'Review the captured information and correct anything that needs changing.',
        },
        {
          step: '03',
          title: 'Access Healthcare',
          desc: 'Explore available hospitals and continue with appointment booking when needed.',
        },
      ],
    },
    features: {
      eyebrow: 'CORE CAPABILITIES',
      heading: 'Designed around natural human speech',
      sub: 'Focused capabilities that remove the friction of forms, menus, and medical jargon.',
      items: [
        {
          tag: 'Voice-First',
          title: 'Voice-first interaction',
          desc: 'Speak naturally instead of navigating complicated forms. Share concerns in your own words at a comfortable pace.',
        },
        {
          tag: 'Multilingual',
          title: 'Multilingual support',
          desc: 'Marathi, Hindi and English — switch or speak naturally in the language you are most comfortable with.',
        },
        {
          tag: 'Structured Intake',
          title: 'Symptom intake',
          desc: 'Capture concerns and prepare a clear summary without claiming to diagnose.',
        },
        {
          tag: 'Connected Care',
          title: 'Hospital discovery',
          desc: 'Explore hospitals available through the connected Medora system.',
        },
        {
          tag: 'Scheduling',
          title: 'Appointment booking',
          desc: 'Find available appointment options and confirm bookings through the voice experience.',
        },
        {
          tag: 'Inclusive Design',
          title: 'Accessible experience',
          desc: 'Designed for patients, caregivers and people who prefer speaking over typing.',
        },
      ],
    },
    access: {
      eyebrow: 'HEALTHCARE ACCESS',
      heading: 'From a simple conversation to healthcare access.',
      desc: 'Start by sharing your concern. When you are ready, explore hospitals and available appointment options through SevaSetu Awaaz.',
      cta: 'Explore Healthcare Access',
      pathwayTitle: 'Guided Care Pathway',
      pathwaySubtitle: 'Connected with Medora',
      pathwaySteps: [
        {
          title: 'Share your concern',
          sub: 'Speak naturally in Marathi, Hindi or English',
        },
        {
          title: 'Review & confirm summary',
          sub: 'Edit or clarify any detail before moving forward',
        },
        {
          title: 'Explore hospitals & book',
          sub: 'View available Medora options and confirm an appointment',
        },
      ],
      pathwayFooter: 'Every booking requires your explicit confirmation.',
    },
    trust: {
      eyebrow: 'SAFETY & TRUST',
      heading: 'Designed with care. Built around your safety.',
      sub: 'Clear boundaries and patient control are built into every step of the experience.',
      points: [
        'You remain in control of your conversation.',
        'Review and confirm your information.',
        'No automatic diagnosis or prescriptions.',
        'Emergency warning signs are handled separately from routine conversations.',
        'Appointment booking requires explicit confirmation.',
      ],
    },
    finalCta: {
      heading: 'Healthcare access begins with being heard.',
      desc: 'Speak in the language you are comfortable with. Take the next step at your own pace.',
      cta: 'Start Talking',
    },
    footer: {
      desc: 'Voice-first healthcare access in Marathi, Hindi and English. Share your concern, review your summary, and access care.',
      navTitle: 'Navigation',
      startTitle: 'Get Started',
      disclaimer:
        'SevaSetu Awaaz supports voice-based symptom intake and appointment access. It does not provide medical diagnosis or prescriptions.',
    },
  },
  mr: {
    descriptor: 'आवाजाद्वारे आरोग्यसेवा प्रवेश',
    nav: {
      how: 'हे कसे कार्य करते',
      features: 'वैशिष्ट्ये',
      about: 'माहिती',
      cta: 'बोलणे सुरू करा',
    },
    hero: {
      eyebrow: 'तुमच्या भाषेत आरोग्यसेवा',
      line1: 'तुमच्या आरोग्याचा संवाद',
      line2Prefix: 'सुरू होतो ',
      line2Accent: 'तुमच्या आवाजाने.',
      desc: 'मराठी, हिंदी किंवा इंग्रजीमध्ये तुमची तक्रार सांगा. सेवासेतू आवाज तुम्हाला तुमच्या समस्या मांडण्यास, पुढील टप्पे समजून घेण्यास आणि आरोग्यसेवा मिळवण्यास मदत करतो.',
      primaryCta: 'संवाद सुरू करा',
      secondaryCta: 'आरोग्य सेवा पहा',
      trust: 'मराठी · हिंदी · English',
      liveLabel: 'ऐकण्यासाठी तयार',
      langTag: 'मराठी · हिंदी · EN',
      sampleQuote: '“काल संध्याकाळपासून मला सौम्य ताप आणि अंगदुखी आहे…”',
      summaryReady: 'सारांश तयार',
      summaryDetail: 'तपासणीसाठी लक्षणे व कालावधी नोंदवला',
    },
    how: {
      eyebrow: 'हे कसे कार्य करते',
      heading: 'आवाजापासून आरोग्यसेवेपर्यंत तीन सोपे टप्पे',
      sub: 'सहज बोलण्यापासून आरोग्यसेवा मिळवण्यापर्यंतचा प्रवास तुमच्या गतीने पूर्ण करा.',
      steps: [
        {
          step: '01',
          title: 'सहज बोला',
          desc: 'तुमच्या पसंतीच्या भाषेत तुमची आरोग्य तक्रार सांगा.',
        },
        {
          step: '02',
          title: 'सारांश तपासा',
          desc: 'नोंदवलेली माहिती तपासा आणि काही बदलायचे असल्यास दुरुस्ती करा.',
        },
        {
          step: '03',
          title: 'आरोग्यसेवा मिळवा',
          desc: 'उपलब्ध रुग्णालये पहा आणि गरज असल्यास अपॉइंटमेंट बुक करा.',
        },
      ],
    },
    features: {
      eyebrow: 'मुख्य क्षमता',
      heading: 'नैसर्गिक संवादाभोवती घडवलेले',
      sub: 'फॉर्म, क्लिष्ट मेनू आणि वैद्यकीय शब्दांचा अडथळा दूर करण्यासाठी तयार केलेली वैशिष्ट्ये.',
      items: [
        {
          tag: 'आवाज प्रथम',
          title: 'आवाजावर आधारित संवाद',
          desc: 'क्लिष्ट फॉर्म भरण्याऐवजी तुमच्या स्वतःच्या शब्दांत सहज बोला.',
        },
        {
          tag: 'बहुभाषिक',
          title: 'बहुभाषिक सहाय्य',
          desc: 'मराठी, हिंदी आणि इंग्रजी — तुम्हाला सोयीस्कर असलेल्या भाषेत बोला.',
        },
        {
          tag: 'नोंदणी',
          title: 'लक्षणांची नोंद',
          desc: 'निदानाचा दावा न करता तुमच्या तक्रारींचा स्पष्ट सारांश तयार होतो.',
        },
        {
          tag: 'मेडोरा',
          title: 'रुग्णालय शोध',
          desc: 'जोडलेल्या मेडोरा प्रणालीद्वारे उपलब्ध रुग्णालये पहा.',
        },
        {
          tag: 'बुकिंग',
          title: 'अपॉइंटमेंट बुकिंग',
          desc: 'व्हॉइस अनुभवातून उपलब्ध वेळा पहा आणि बुकिंग निश्चित करा.',
        },
        {
          tag: 'सुलभता',
          title: 'सुलभ अनुभव',
          desc: 'रुग्ण, काळजीवाहू आणि टायपिंगपेक्षा बोलणे पसंत करणाऱ्यांसाठी तयार.',
        },
      ],
    },
    access: {
      eyebrow: 'आरोग्यसेवा प्रवेश',
      heading: 'एका साध्या संवादातून आरोग्यसेवेपर्यंत.',
      desc: 'तुमची तक्रार सांगून सुरुवात करा. तयार झाल्यावर सेवासेतू आवाजद्वारे रुग्णालये आणि उपलब्ध अपॉइंटमेंट पर्याय पहा.',
      cta: 'आरोग्यसेवा प्रवेश पहा',
      pathwayTitle: 'मार्गदर्शित आरोग्य प्रवास',
      pathwaySubtitle: 'मेडोरा प्रणालीशी जोडलेले',
      pathwaySteps: [
        { title: 'तुमची तक्रार सांगा', sub: 'मराठी, हिंदी किंवा इंग्रजीत सहज बोला' },
        { title: 'सारांश तपासा व निश्चित करा', sub: 'पुढे जाण्यापूर्वी कोणताही तपशील दुरुस्त करा' },
        { title: 'रुग्णालये पहा व बुक करा', sub: 'उपलब्ध मेडोरा पर्याय पाहून अपॉइंटमेंट निश्चित करा' },
      ],
      pathwayFooter: 'तुमच्या स्पष्ट संमतीशिवाय कोणतेही बुकिंग केले जात नाही.',
    },
    trust: {
      eyebrow: 'सुरक्षा आणि विश्वास',
      heading: 'काळजीपूर्वक तयार. तुमच्या सुरक्षिततेभोवती रचलेले.',
      sub: 'संवादाच्या प्रत्येक टप्प्यावर स्पष्ट मर्यादा आणि तुमचे पूर्ण नियंत्रण.',
      points: [
        'तुमच्या संवादावर तुमचे पूर्ण नियंत्रण राहते.',
        'तुमची माहिती तपासा आणि निश्चित करा.',
        'कोणतेही स्वयंचलित निदान किंवा औषधोपचार नाही.',
        'तातडीची लक्षणे नेहमीच्या संवादापेक्षा वेगळी हाताळली जातात.',
        'अपॉइंटमेंट बुकिंगसाठी तुमची स्पष्ट संमती आवश्यक असते.',
      ],
    },
    finalCta: {
      heading: 'आरोग्यसेवेची सुरुवात तुमचे म्हणणे ऐकून घेण्यापासून होते.',
      desc: 'तुम्हाला सोयीस्कर वाटेल त्या भाषेत बोला. तुमच्या गतीने पुढचे पाऊल टाका.',
      cta: 'बोलणे सुरू करा',
    },
    footer: {
      desc: 'मराठी, हिंदी आणि इंग्रजीमध्ये आवाजाद्वारे आरोग्यसेवा प्रवेश.',
      navTitle: 'नेव्हिगेशन',
      startTitle: 'सुरुवात करा',
      disclaimer:
        'सेवासेतू आवाज ही व्हॉइस-सहाय्यित आरोग्य तक्रार नोंदणी प्रणाली आहे. ती वैद्यकीय निदान किंवा प्रिस्क्रिप्शन देत नाही.',
    },
  },
  hi: {
    descriptor: 'आवाज़ से स्वास्थ्य सेवा तक पहुँच',
    nav: {
      how: 'यह कैसे काम करता है',
      features: 'विशेषताएँ',
      about: 'जानकारी',
      cta: 'बात शुरू करें',
    },
    hero: {
      eyebrow: 'आपकी भाषा में स्वास्थ्य सेवा',
      line1: 'आपकी सेहत की बात',
      line2Prefix: 'शुरू होती है ',
      line2Accent: 'आपकी आवाज़ से।',
      desc: 'मराठी, हिंदी या अंग्रेज़ी में अपनी परेशानी बताएं। सेवासेतु आवाज़ आपको अपनी बात साझा करने, अगले कदम समझने और स्वास्थ्य सेवाओं तक पहुँचने में मदद करता है।',
      primaryCta: 'बातचीत शुरू करें',
      secondaryCta: 'स्वास्थ्य सेवाएँ देखें',
      trust: 'मराठी · हिंदी · English',
      liveLabel: 'सुनने के लिए तैयार',
      langTag: 'मराठी · हिंदी · EN',
      sampleQuote: '“कल शाम से मुझे हल्का बुखार और शरीर में दर्द है…”',
      summaryReady: 'सारांश तैयार',
      summaryDetail: 'समीक्षा के लिए लक्षण और अवधि दर्ज',
    },
    how: {
      eyebrow: 'यह कैसे काम करता है',
      heading: 'आवाज़ से स्वास्थ्य सेवा तक तीन सरल कदम',
      sub: 'सहज बोलने से लेकर स्वास्थ्य सेवा तक पहुँचने का आसान रास्ता।',
      steps: [
        {
          step: '01',
          title: 'सहजता से बोलें',
          desc: 'अपनी पसंदीदा भाषा में अपनी स्वास्थ्य चिंता साझा करें।',
        },
        {
          step: '02',
          title: 'सारांश की समीक्षा करें',
          desc: 'दर्ज की गई जानकारी जाँचें और ज़रूरत हो तो बदलाव करें।',
        },
        {
          step: '03',
          title: 'स्वास्थ्य सेवा प्राप्त करें',
          desc: 'उपलब्ध अस्पताल देखें और ज़रूरत होने पर अपॉइंटमेंट बुक करें।',
        },
      ],
    },
    features: {
      eyebrow: 'मुख्य क्षमताएँ',
      heading: 'स्वाभाविक बातचीत के लिए निर्मित',
      sub: 'फ़ॉर्म, जटिल मेन्यू और चिकित्सकीय शब्दों की बाधा दूर करने के लिए डिज़ाइन की गई क्षमताएँ।',
      items: [
        {
          tag: 'वॉइस-फर्स्ट',
          title: 'आवाज़-आधारित संवाद',
          desc: 'जटिल फ़ॉर्म भरने के बजाय अपने शब्दों में स्वाभाविक रूप से बोलें।',
        },
        {
          tag: 'बहुभाषी',
          title: 'बहुभाषी सहायता',
          desc: 'मराठी, हिंदी और अंग्रेज़ी — जिस भाषा में आप सहज हों, उसी में बात करें।',
        },
        {
          tag: 'इनटेक',
          title: 'लक्षणों का सारांश',
          desc: 'बिना किसी निदान के दावे के आपकी बात का स्पष्ट सारांश तैयार होता है।',
        },
        {
          tag: 'मेडोरा',
          title: 'अस्पताल खोजें',
          desc: 'जुड़े हुए मेडोरा सिस्टम के माध्यम से उपलब्ध अस्पताल देखें।',
        },
        {
          tag: 'बुकिंग',
          title: 'अपॉइंटमेंट बुकिंग',
          desc: 'वॉइस अनुभव के माध्यम से उपलब्ध समय देखें और बुकिंग की पुष्टि करें।',
        },
        {
          tag: 'सुलभता',
          title: 'सुलभ अनुभव',
          desc: 'मरीज़ों, देखभाल करने वालों और टाइप करने के बजाय बोलना पसंद करने वालों के लिए।',
        },
      ],
    },
    access: {
      eyebrow: 'स्वास्थ्य सेवा पहुँच',
      heading: 'एक सरल बातचीत से स्वास्थ्य सेवा तक।',
      desc: 'अपनी चिंता साझा करके शुरुआत करें। जब आप तैयार हों, तो सेवासेतु आवाज़ के माध्यम से अस्पताल और उपलब्ध अपॉइंटमेंट विकल्प देखें।',
      cta: 'स्वास्थ्य सेवा पहुँच देखें',
      pathwayTitle: 'मार्गदर्शित सेवा पथ',
      pathwaySubtitle: 'मेडोरा से जुड़ा हुआ',
      pathwaySteps: [
        { title: 'अपनी चिंता साझा करें', sub: 'मराठी, हिंदी या अंग्रेज़ी में सहजता से बोलें' },
        { title: 'सारांश जाँचें और पुष्टि करें', sub: 'आगे बढ़ने से पहले कोई भी विवरण सुधारें' },
        { title: 'अस्पताल देखें और बुक करें', sub: 'उपलब्ध मेडोरा विकल्प देखें और अपॉइंटमेंट कन्फर्म करें' },
      ],
      pathwayFooter: 'आपकी स्पष्ट पुष्टि के बिना कोई भी बुकिंग नहीं की जाती।',
    },
    trust: {
      eyebrow: 'सुरक्षा और विश्वास',
      heading: 'देखभाल के साथ डिज़ाइन किया गया। आपकी सुरक्षा पर केंद्रित।',
      sub: 'बातचीत के हर चरण में स्पष्ट सीमाएँ और आपका पूरा नियंत्रण।',
      points: [
        'आपकी बातचीत पर आपका पूरा नियंत्रण रहता है।',
        'अपनी जानकारी की समीक्षा करें और पुष्टि करें।',
        'कोई स्वचालित निदान या दवा का पर्चा नहीं।',
        'आपातकालीन चेतावनी संकेतों को सामान्य बातचीत से अलग संभाला जाता है।',
        'अपॉइंटमेंट बुकिंग के लिए आपकी स्पष्ट पुष्टि आवश्यक है।',
      ],
    },
    finalCta: {
      heading: 'स्वास्थ्य सेवा की शुरुआत आपकी बात सुने जाने से होती है।',
      desc: 'उस भाषा में बोलें जिसमें आप सहज हैं। अपनी गति से अगला कदम बढ़ाएं।',
      cta: 'बात शुरू करें',
    },
    footer: {
      desc: 'मराठी, हिंदी और अंग्रेज़ी में आवाज़-आधारित स्वास्थ्य सेवा पहुँच।',
      navTitle: 'नेविगेशन',
      startTitle: 'शुरुआत करें',
      disclaimer:
        'सेवासेतु आवाज़ एक वॉइस-सहायता प्राप्त स्वास्थ्य सेवा उपकरण है। यह चिकित्सा निदान या प्रिस्क्रिप्शन प्रदान नहीं करता है।',
    },
  },
};

// ─────────────────────────────────────────────────────────
// Signature Hero Voice Experience Artwork
// ─────────────────────────────────────────────────────────
const VoiceSignatureArtwork: React.FC<{
  liveLabel: string;
  langTag: string;
  sampleQuote: string;
  summaryReady: string;
  summaryDetail: string;
  onStartVoice: () => void;
}> = ({ liveLabel, langTag, sampleQuote, summaryReady, summaryDetail, onStartVoice }) => {
  const waveBars = [12, 22, 32, 18, 36, 26, 14, 30, 38, 24, 16, 28, 20, 12];

  return (
    <div className="relative mx-auto w-full max-w-[540px] lg:max-w-none">
      {/* Soft ambient clinical teal glow behind composition */}
      <div
        className="pointer-events-none absolute -inset-6 rounded-[40px] blur-2xl"
        style={{
          background:
            'radial-gradient(circle at 55% 42%, rgba(20, 184, 166, 0.16), rgba(204, 251, 241, 0.24) 45%, transparent 72%)',
        }}
        aria-hidden="true"
      />

      {/* Primary editorial photo + voice studio frame */}
      <div className="relative rounded-2xl border border-slate-200/90 bg-white p-3 sm:p-4 shadow-[0_24px_60px_-24px_rgba(15,23,42,0.14)]">
        <div className="relative overflow-hidden rounded-xl bg-slate-100">
          <img
            src="/images/hero-voice-care.jpg"
            alt="Woman speaking naturally into her smartphone at home to share health concerns"
            className="h-[260px] sm:h-[320px] w-full object-cover object-center"
          />
          <div
            className="pointer-events-none absolute inset-0 bg-gradient-to-t from-slate-900/45 via-slate-900/5 to-transparent"
            aria-hidden="true"
          />

          {/* Top floating status & language pills */}
          <div className="absolute top-3.5 inset-x-3.5 flex items-center justify-between gap-2">
            <div className="inline-flex items-center gap-2 rounded-lg border border-white/60 bg-white/90 backdrop-blur-md px-2.5 py-1 shadow-sm">
              <span className="h-2 w-2 rounded-full bg-teal-600 animate-pulse" />
              <span className="text-[11px] font-semibold tracking-wide text-slate-800">
                {liveLabel}
              </span>
            </div>

            <div className="inline-flex items-center gap-1.5 rounded-lg border border-white/60 bg-white/90 backdrop-blur-md px-2.5 py-1 text-[11px] font-semibold text-slate-700 shadow-sm">
              <Globe className="h-3 w-3 text-teal-700" aria-hidden="true" />
              <span>{langTag}</span>
            </div>
          </div>
        </div>

        {/* Bottom Voice Interaction & Transcription Bar */}
        <div className="mt-3 rounded-xl border border-slate-200/80 bg-[#F8FAFA] p-4 space-y-3">
          <div className="flex items-center gap-3.5">
            {/* Interactive Voice Orb */}
            <div className="relative shrink-0 flex items-center justify-center">
              <span
                className="absolute h-14 w-14 rounded-full bg-teal-500/15 animate-awaaz-breathe"
                aria-hidden="true"
              />
              <button
                type="button"
                onClick={onStartVoice}
                aria-label="Start voice conversation"
                className="relative z-10 flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-b from-teal-600 to-teal-800 text-white shadow-md shadow-teal-700/25 transition-transform hover:scale-105 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal-500/30"
              >
                <Mic className="h-5 w-5 stroke-[1.85]" aria-hidden="true" />
              </button>
            </div>

            {/* Waveform + Spoken Quote */}
            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="flex items-center gap-1 h-5" aria-hidden="true">
                {waveBars.map((height, idx) => (
                  <span
                    key={idx}
                    className="w-1 rounded-full bg-teal-700/75 animate-awaaz-wave"
                    style={{
                      height: `${Math.round(height * 0.52)}px`,
                      animationDelay: `${idx * 0.08}s`,
                      opacity: 0.45 + (height / 38) * 0.55,
                    }}
                  />
                ))}
              </div>
              <p className="text-xs sm:text-sm font-medium text-slate-800 leading-snug">
                {sampleQuote}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2.5 border-t border-slate-200/70">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <AudioLines className="h-3.5 w-3.5 text-teal-700 shrink-0" aria-hidden="true" />
              {summaryDetail}
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-md bg-teal-50 border border-teal-200/80 px-2.5 py-0.5 text-[11px] font-semibold text-teal-800">
              <CheckCircle2 className="h-3 w-3 text-teal-700" aria-hidden="true" />
              {summaryReady}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};

// ─────────────────────────────────────────────────────────
// Language Selector
// ─────────────────────────────────────────────────────────
const LangSelector: React.FC<{
  selected: LangCode;
  onChange: (code: LangCode) => void;
}> = ({ selected, onChange }) => {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const current = LANG_OPTIONS.find((l) => l.code === selected) ?? LANG_OPTIONS[2];

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((p) => !p)}
        className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200/90 bg-white text-slate-700 text-xs font-semibold hover:border-teal-400 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label="Select language"
      >
        <Globe className="w-3.5 h-3.5 text-teal-700" aria-hidden="true" />
        <span>{current.native}</span>
        <ChevronDown className="w-3 h-3 text-slate-400" aria-hidden="true" />
      </button>

      {open && (
        <div
          role="listbox"
          className="absolute right-0 mt-1.5 w-36 bg-white border border-slate-200 rounded-xl shadow-lg z-50 overflow-hidden py-1"
        >
          {LANG_OPTIONS.map((opt) => (
            <button
              key={opt.code}
              type="button"
              role="option"
              aria-selected={selected === opt.code}
              onClick={() => {
                onChange(opt.code);
                setOpen(false);
              }}
              className={`w-full flex items-center justify-between px-3.5 py-2 text-xs font-semibold transition-colors ${selected === opt.code
                ? 'bg-teal-50 text-teal-800'
                : 'text-slate-700 hover:bg-slate-50'
                }`}
            >
              <span>{opt.native}</span>
              <span className="text-[10px] font-medium text-slate-400">{opt.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

// ─────────────────────────────────────────────────────────
// Main Landing Page
// ─────────────────────────────────────────────────────────
const SevasetuLanding: React.FC = () => {
  const [lang, setLang] = useState<LangCode>('en');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const navigate = useNavigate();

  const t = COPY[lang];

  useEffect(() => {
    document.title = 'SevaSetu Awaaz — Voice-first healthcare access';
  }, []);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const scrollTo = (id: string) => {
    setMobileMenuOpen(false);
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleStartTalking = () => {
    navigate('/awaaz');
  };

  const handleExploreServices = () => {
    navigate('/awaaz');
  };

  const stepIcons = [Mic, CheckCircle2, Building2];
  const trustIcons = [Lock, CheckCircle2, ShieldCheck, AlertTriangle, Volume2];

  return (
    <div className="min-h-screen bg-[#FAFBFB] text-slate-900 font-sans overflow-x-hidden selection:bg-teal-100 selection:text-teal-900">
      {/* ══════════════════════════════════════════════════
          MINIMAL NAVIGATION
      ══════════════════════════════════════════════════ */}
      <header
        className={`fixed top-0 inset-x-0 z-50 transition-all duration-200 ${scrolled
          ? 'bg-white/95 backdrop-blur-md border-b border-slate-200/80 shadow-[0_1px_12px_rgba(15,23,42,0.04)]'
          : 'bg-[#FAFBFB]/85 backdrop-blur-sm border-b border-transparent'
          }`}
        role="banner"
      >
        <div className="max-w-6xl mx-auto px-5 sm:px-8 h-[72px] flex items-center justify-between gap-4">
          <Link
            to="/"
            className="flex items-center gap-3 shrink-0 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500"
            aria-label="SevaSetu Awaaz home"
          >
            <img
              src="/sevasetu-logo.png"
              alt="SevaSetu Awaaz"
              className="h-9 w-9 rounded-lg border border-slate-200 bg-white object-contain p-1 shadow-[0_1px_2px_rgba(15,23,42,0.05)]"
            />
            <div className="leading-tight">
              <span className="block text-[15px] font-bold tracking-tight text-slate-900 font-headline">
                SevaSetu Awaaz
              </span>
              <span className="hidden sm:block text-[11px] font-medium text-slate-500">
                {t.descriptor}
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-8" aria-label="Primary navigation">
            <button
              type="button"
              onClick={() => scrollTo('how-it-works')}
              className="text-sm font-medium text-slate-600 hover:text-teal-800 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 rounded"
            >
              {t.nav.how}
            </button>
            <button
              type="button"
              onClick={() => scrollTo('features')}
              className="text-sm font-medium text-slate-600 hover:text-teal-800 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 rounded"
            >
              {t.nav.features}
            </button>
            <button
              type="button"
              onClick={() => scrollTo('about')}
              className="text-sm font-medium text-slate-600 hover:text-teal-800 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 rounded"
            >
              {t.nav.about}
            </button>
          </nav>

          <div className="hidden md:flex items-center gap-3">
            <LangSelector selected={lang} onChange={setLang} />
            <button
              type="button"
              onClick={handleStartTalking}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-sm font-semibold shadow-[0_1px_2px_rgba(15,23,42,0.05)] transition-all active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2"
            >
              <Mic className="w-3.5 h-3.5" aria-hidden="true" />
              {t.nav.cta}
            </button>
          </div>

          <button
            type="button"
            className="md:hidden p-2 rounded-lg text-slate-700 hover:bg-slate-100 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500"
            onClick={() => setMobileMenuOpen((p) => !p)}
            aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-nav"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {mobileMenuOpen && (
          <div
            id="mobile-nav"
            className="md:hidden bg-white border-t border-slate-200 px-5 py-4 space-y-1 shadow-md"
          >
            <button
              type="button"
              onClick={() => scrollTo('how-it-works')}
              className="w-full text-left px-3 py-2.5 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              {t.nav.how}
            </button>
            <button
              type="button"
              onClick={() => scrollTo('features')}
              className="w-full text-left px-3 py-2.5 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              {t.nav.features}
            </button>
            <button
              type="button"
              onClick={() => scrollTo('about')}
              className="w-full text-left px-3 py-2.5 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              {t.nav.about}
            </button>
            <div className="pt-3 mt-2 border-t border-slate-100 flex items-center justify-between gap-3">
              <LangSelector selected={lang} onChange={setLang} />
              <button
                type="button"
                onClick={handleStartTalking}
                className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-teal-700 text-white text-sm font-semibold"
              >
                <Mic className="w-4 h-4" aria-hidden="true" />
                {t.nav.cta}
              </button>
            </div>
          </div>
        )}
      </header>

      {/* ══════════════════════════════════════════════════
          HERO SECTION
      ══════════════════════════════════════════════════ */}
      <section
        className="relative pt-28 pb-20 md:pt-36 md:pb-28 px-5 sm:px-8 border-b border-slate-200/70"
        aria-labelledby="hero-heading"
      >
        <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-12 items-center">
          {/* Left Copy */}
          <div className="lg:col-span-6 space-y-7">
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-teal-700">
              {t.hero.eyebrow}
            </p>

            <h1
              id="hero-heading"
              className="font-headline text-4xl sm:text-5xl lg:text-[3.45rem] font-extrabold tracking-[-0.03em] text-slate-900 leading-[1.08]"
            >
              <span className="block">{t.hero.line1}</span>
              <span className="block">
                {t.hero.line2Prefix}
                <span className="text-teal-700">{t.hero.line2Accent}</span>
              </span>
            </h1>

            <p className="text-base sm:text-[17px] text-slate-600 leading-[1.68] max-w-lg">
              {t.hero.desc}
            </p>

            <div className="flex flex-col sm:flex-row sm:items-center gap-3.5 pt-1">
              <button
                type="button"
                onClick={handleStartTalking}
                className="inline-flex items-center justify-center gap-2.5 px-6 py-3.5 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-sm font-semibold shadow-sm transition-all active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2"
              >
                <Mic className="w-4 h-4" aria-hidden="true" />
                {t.hero.primaryCta}
              </button>

              <button
                type="button"
                onClick={handleExploreServices}
                className="group inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-lg border border-slate-300/90 bg-white text-slate-800 text-sm font-semibold hover:border-teal-500 hover:text-teal-800 transition-all active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2"
              >
                <span>{t.hero.secondaryCta}</span>
                <ArrowRight
                  className="w-4 h-4 text-slate-500 group-hover:text-teal-700 group-hover:translate-x-0.5 transition-transform"
                  aria-hidden="true"
                />
              </button>
            </div>

            <div className="pt-1 flex items-center gap-3 text-xs font-semibold tracking-wide text-slate-500">
              <span className="inline-block h-px w-5 bg-teal-600/50" aria-hidden="true" />
              <span>{t.hero.trust}</span>
            </div>
          </div>

          {/* Right Signature Voice Artwork */}
          <div className="lg:col-span-6">
            <VoiceSignatureArtwork
              liveLabel={t.hero.liveLabel}
              langTag={t.hero.langTag}
              sampleQuote={t.hero.sampleQuote}
              summaryReady={t.hero.summaryReady}
              summaryDetail={t.hero.summaryDetail}
              onStartVoice={handleStartTalking}
            />
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════
          HOW IT WORKS — REFINED HORIZONTAL JOURNEY
      ══════════════════════════════════════════════════ */}
      <section
        id="how-it-works"
        className="py-20 md:py-24 px-5 sm:px-8 bg-white border-b border-slate-200/70"
        aria-labelledby="how-heading"
      >
        <div className="max-w-6xl mx-auto">
          <div className="max-w-2xl space-y-2.5 mb-14">
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-teal-700">
              {t.how.eyebrow}
            </p>
            <h2
              id="how-heading"
              className="font-headline text-2xl sm:text-3xl md:text-[2.25rem] font-bold tracking-[-0.02em] text-slate-900 leading-tight"
            >
              {t.how.heading}
            </h2>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
              {t.how.sub}
            </p>
          </div>

          <div className="relative grid grid-cols-1 md:grid-cols-3 gap-10 md:gap-8">
            {/* Horizontal connecting line on desktop */}
            <div
              className="hidden md:block absolute top-6 left-[2.25rem] right-[2.25rem] h-px bg-slate-200"
              aria-hidden="true"
            />

            {t.how.steps.map((item, idx) => {
              const Icon = stepIcons[idx];
              return (
                <div key={item.step} className="relative flex flex-col">
                  <div className="flex items-center gap-3 mb-5">
                    <div className="relative z-10 flex h-12 w-12 items-center justify-center rounded-xl border border-teal-200/80 bg-[#EFF8F7] text-teal-800 shadow-[0_1px_2px_rgba(15,23,42,0.05)]">
                      <Icon className="w-5 h-5" aria-hidden="true" />
                    </div>
                    <span className="relative z-10 bg-white pr-3 text-xs font-bold tracking-[0.16em] text-teal-700">
                      {item.step}
                    </span>
                  </div>

                  <h3 className="font-headline text-lg font-bold text-slate-900 mb-2">
                    {item.title}
                  </h3>
                  <p className="text-sm text-slate-600 leading-relaxed max-w-xs">
                    {item.desc}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════
          CORE CAPABILITIES — EDITORIAL ASYMMETRIC GRID
      ══════════════════════════════════════════════════ */}
      <section
        id="features"
        className="py-20 md:py-24 px-5 sm:px-8 bg-[#FAFBFB] border-b border-slate-200/70"
        aria-labelledby="features-heading"
      >
        <div className="max-w-6xl mx-auto">
          <div className="max-w-2xl space-y-2.5 mb-12">
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-teal-700">
              {t.features.eyebrow}
            </p>
            <h2
              id="features-heading"
              className="font-headline text-2xl sm:text-3xl md:text-[2.25rem] font-bold tracking-[-0.02em] text-slate-900 leading-tight"
            >
              {t.features.heading}
            </h2>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
              {t.features.sub}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
            {/* 1. Voice-first interaction — Featured wide surface */}
            <div className="md:col-span-7 rounded-2xl border border-slate-200/90 bg-white p-7 sm:p-8 shadow-[0_6px_24px_-16px_rgba(15,23,42,0.08)] flex flex-col justify-between gap-6">
              <div className="flex items-center justify-between gap-3">
                <div className="w-11 h-11 rounded-xl bg-teal-700 text-white flex items-center justify-center shadow-[0_1px_2px_rgba(15,23,42,0.05)]">
                  <Mic className="w-5 h-5" aria-hidden="true" />
                </div>
                <span className="text-[11px] font-semibold uppercase tracking-wider text-teal-800 bg-[#EFF8F7] border border-teal-200/70 px-2.5 py-1 rounded-md">
                  {t.features.items[0].tag}
                </span>
              </div>
              <div>
                <h3 className="font-headline text-xl font-bold text-slate-900 mb-2">
                  {t.features.items[0].title}
                </h3>
                <p className="text-sm sm:text-[15px] text-slate-600 leading-relaxed max-w-lg">
                  {t.features.items[0].desc}
                </p>
              </div>
            </div>

            {/* 2. Multilingual support — Highlighted mint-tinted surface */}
            <div className="md:col-span-5 rounded-2xl border border-teal-200/80 bg-[#EFF8F7] p-7 sm:p-8 flex flex-col justify-between gap-6">
              <div className="flex items-center justify-between gap-3">
                <div className="w-11 h-11 rounded-xl bg-white border border-teal-200/80 text-teal-700 flex items-center justify-center shadow-[0_1px_2px_rgba(15,23,42,0.05)]">
                  <Globe className="w-5 h-5" aria-hidden="true" />
                </div>
                <div className="flex items-center gap-1.5 text-[11px] font-semibold text-teal-900">
                  <span className="rounded bg-white/90 px-2 py-0.5 border border-teal-200/70">मराठी</span>
                  <span className="rounded bg-white/90 px-2 py-0.5 border border-teal-200/70">हिंदी</span>
                  <span className="rounded bg-white/90 px-2 py-0.5 border border-teal-200/70">EN</span>
                </div>
              </div>
              <div>
                <h3 className="font-headline text-xl font-bold text-slate-900 mb-2">
                  {t.features.items[1].title}
                </h3>
                <p className="text-sm sm:text-[15px] text-slate-700 leading-relaxed">
                  {t.features.items[1].desc}
                </p>
              </div>
            </div>

            {/* 3. Symptom intake */}
            <div className="md:col-span-4 rounded-2xl border border-slate-200/90 bg-white p-6 sm:p-7 flex flex-col justify-between gap-5">
              <div className="flex items-center justify-between">
                <div className="w-10 h-10 rounded-lg bg-slate-50 border border-slate-200 text-teal-700 flex items-center justify-center">
                  <FileText className="w-5 h-5" aria-hidden="true" />
                </div>
                <span className="text-[11px] font-semibold text-slate-500">
                  {t.features.items[2].tag}
                </span>
              </div>
              <div>
                <h3 className="font-headline text-base font-bold text-slate-900 mb-1.5">
                  {t.features.items[2].title}
                </h3>
                <p className="text-sm text-slate-600 leading-relaxed">
                  {t.features.items[2].desc}
                </p>
              </div>
            </div>

            {/* 4. Hospital discovery */}
            <div className="md:col-span-4 rounded-2xl border border-slate-200/90 bg-white p-6 sm:p-7 flex flex-col justify-between gap-5">
              <div className="flex items-center justify-between">
                <div className="w-10 h-10 rounded-lg bg-slate-50 border border-slate-200 text-teal-700 flex items-center justify-center">
                  <Building2 className="w-5 h-5" aria-hidden="true" />
                </div>
                <span className="text-[11px] font-semibold text-slate-500">
                  {t.features.items[3].tag}
                </span>
              </div>
              <div>
                <h3 className="font-headline text-base font-bold text-slate-900 mb-1.5">
                  {t.features.items[3].title}
                </h3>
                <p className="text-sm text-slate-600 leading-relaxed">
                  {t.features.items[3].desc}
                </p>
              </div>
            </div>

            {/* 5. Appointment booking */}
            <div className="md:col-span-4 rounded-2xl border border-slate-200/90 bg-white p-6 sm:p-7 flex flex-col justify-between gap-5">
              <div className="flex items-center justify-between">
                <div className="w-10 h-10 rounded-lg bg-slate-50 border border-slate-200 text-teal-700 flex items-center justify-center">
                  <Calendar className="w-5 h-5" aria-hidden="true" />
                </div>
                <span className="text-[11px] font-semibold text-slate-500">
                  {t.features.items[4].tag}
                </span>
              </div>
              <div>
                <h3 className="font-headline text-base font-bold text-slate-900 mb-1.5">
                  {t.features.items[4].title}
                </h3>
                <p className="text-sm text-slate-600 leading-relaxed">
                  {t.features.items[4].desc}
                </p>
              </div>
            </div>

            {/* 6. Accessible experience — Full-width horizontal feature strip */}
            <div className="md:col-span-12 rounded-2xl border border-slate-200/90 bg-white px-6 py-5 sm:px-8 sm:py-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-start sm:items-center gap-4">
                <div className="w-10 h-10 rounded-lg bg-[#EFF8F7] border border-teal-200/70 text-teal-700 flex items-center justify-center shrink-0">
                  <Users className="w-5 h-5" aria-hidden="true" />
                </div>
                <div>
                  <h3 className="font-headline text-base font-bold text-slate-900">
                    {t.features.items[5].title}
                  </h3>
                  <p className="text-sm text-slate-600 mt-0.5">
                    {t.features.items[5].desc}
                  </p>
                </div>
              </div>
              <span className="self-start sm:self-center shrink-0 text-[11px] font-semibold uppercase tracking-wider text-teal-800 bg-[#EFF8F7] border border-teal-200/70 px-3 py-1 rounded-md">
                {t.features.items[5].tag}
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════
          HEALTHCARE ACCESS — PROMINENT SPLIT LAYOUT
      ══════════════════════════════════════════════════ */}
      <section
        id="about"
        className="py-20 md:py-24 px-5 sm:px-8 bg-white border-b border-slate-200/70"
        aria-labelledby="access-heading"
      >
        <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-6 space-y-5">
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-teal-700">
              {t.access.eyebrow}
            </p>
            <h2
              id="access-heading"
              className="font-headline text-2xl sm:text-3xl md:text-[2.35rem] font-bold tracking-[-0.02em] text-slate-900 leading-[1.15]"
            >
              {t.access.heading}
            </h2>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed max-w-lg">
              {t.access.desc}
            </p>
            <div className="pt-2">
              <button
                type="button"
                onClick={handleExploreServices}
                className="group inline-flex items-center gap-2.5 px-6 py-3.5 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-sm font-semibold shadow-sm transition-all active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2"
              >
                <span>{t.access.cta}</span>
                <ArrowRight
                  className="w-4 h-4 group-hover:translate-x-0.5 transition-transform"
                  aria-hidden="true"
                />
              </button>
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="rounded-2xl border border-slate-200/90 bg-[#FAFBFB] p-5 sm:p-6 shadow-[0_12px_32px_-20px_rgba(15,23,42,0.1)] space-y-4">
              <div className="overflow-hidden rounded-xl border border-slate-200/70">
                <img
                  src="/images/healthcare-access.jpg"
                  alt="Doctor listening attentively to a patient during a clinic consultation"
                  className="h-44 sm:h-52 w-full object-cover object-center"
                />
              </div>

              <div className="flex items-center justify-between gap-3 pb-3 border-b border-slate-200/80">
                <div>
                  <p className="font-headline text-sm font-bold text-slate-900">
                    {t.access.pathwayTitle}
                  </p>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {t.access.pathwaySubtitle}
                  </p>
                </div>
                <div className="h-9 w-9 rounded-lg bg-[#EFF8F7] border border-teal-200/80 flex items-center justify-center text-teal-700">
                  <Building2 className="w-4 h-4" aria-hidden="true" />
                </div>
              </div>

              {/* Vertical connected 3-step pathway */}
              <div className="relative py-5 space-y-5">
                <div
                  className="absolute left-[15px] top-9 bottom-9 w-px bg-teal-200"
                  aria-hidden="true"
                />
                {t.access.pathwaySteps.map((step, i) => (
                  <div key={step.title} className="relative flex items-start gap-4">
                    <div
                      className={`relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-bold ${i === 2
                        ? 'bg-teal-700 text-white shadow-[0_1px_2px_rgba(15,23,42,0.05)]'
                        : 'bg-white text-teal-800 border border-teal-200'
                        }`}
                    >
                      0{i + 1}
                    </div>
                    <div className="rounded-xl border border-slate-200/80 bg-white px-4 py-3 flex-1">
                      <p className="text-sm font-bold text-slate-900">{step.title}</p>
                      <p className="text-xs text-slate-600 mt-0.5 leading-relaxed">
                        {step.sub}
                      </p>
                    </div>
                  </div>
                ))}
              </div>

              <div className="pt-3 border-t border-slate-200/80 flex items-center gap-2 text-xs font-medium text-slate-600">
                <ShieldCheck className="w-4 h-4 text-teal-700 shrink-0" aria-hidden="true" />
                <span>{t.access.pathwayFooter}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════
          SAFETY & TRUST — STRUCTURED CHECKLIST
      ══════════════════════════════════════════════════ */}
      <section
        className="py-20 md:py-24 px-5 sm:px-8 bg-[#FAFBFB] border-b border-slate-200/70"
        aria-labelledby="trust-heading"
      >
        <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-start">
          <div className="lg:col-span-5 space-y-4">
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-teal-700">
              {t.trust.eyebrow}
            </p>
            <h2
              id="trust-heading"
              className="font-headline text-2xl sm:text-3xl font-bold tracking-[-0.02em] text-slate-900 leading-tight"
            >
              {t.trust.heading}
            </h2>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
              {t.trust.sub}
            </p>
          </div>

          <div className="lg:col-span-7">
            <ul className="rounded-2xl border border-slate-200/90 bg-white divide-y divide-slate-100 shadow-[0_1px_2px_rgba(15,23,42,0.05)]">
              {t.trust.points.map((point, idx) => {
                const Icon = trustIcons[idx];
                return (
                  <li key={point} className="flex items-center gap-4 px-5 py-4 sm:px-6 sm:py-5">
                    <div className="w-9 h-9 rounded-lg bg-[#EFF8F7] border border-teal-200/70 flex items-center justify-center shrink-0">
                      <Icon className="w-4 h-4 text-teal-700" aria-hidden="true" />
                    </div>
                    <span className="text-sm sm:text-[15px] font-medium text-slate-800 leading-relaxed">
                      {point}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════
          FINAL CTA — SOFT MINT/TEAL TREATMENT
      ══════════════════════════════════════════════════ */}
      <section
        className="py-20 md:py-24 px-5 sm:px-8 bg-gradient-to-b from-[#EFF8F7] to-[#E5F4F2] border-b border-teal-200/60"
        aria-labelledby="cta-heading"
      >
        <div className="max-w-3xl mx-auto text-center space-y-6">
          <h2
            id="cta-heading"
            className="font-headline text-3xl sm:text-4xl md:text-[2.65rem] font-extrabold tracking-[-0.025em] text-slate-900 leading-tight"
          >
            {t.finalCta.heading}
          </h2>
          <p className="text-sm sm:text-base text-slate-600 leading-relaxed max-w-lg mx-auto">
            {t.finalCta.desc}
          </p>
          <div className="pt-2">
            <button
              type="button"
              onClick={handleStartTalking}
              className="inline-flex items-center justify-center gap-2.5 px-8 py-4 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-sm font-semibold shadow-sm transition-all active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:ring-offset-2"
            >
              <Mic className="w-4 h-4" aria-hidden="true" />
              {t.finalCta.cta}
            </button>
          </div>
          <p className="text-xs font-semibold text-slate-500 tracking-wide pt-1">
            {t.hero.trust}
          </p>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════
          FOOTER
      ══════════════════════════════════════════════════ */}
      <footer className="bg-slate-900 text-slate-400 px-5 sm:px-8 py-14" role="contentinfo">
        <div className="max-w-6xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-10">
          <div className="space-y-3.5">
            <div className="flex items-center gap-2.5">
              <img
                src="/sevasetu-logo.png"
                alt="SevaSetu Awaaz"
                className="h-8 w-8 rounded-lg bg-white object-contain p-1"
              />
              <span className="text-white font-bold text-sm font-headline">SevaSetu Awaaz</span>
            </div>
            <p className="text-xs leading-relaxed max-w-xs text-slate-400">
              {t.footer.desc}
            </p>
            <p className="text-xs font-medium text-slate-500">मराठी · हिंदी · English</p>
          </div>

          <nav aria-label="Footer navigation" className="space-y-2.5">
            <p className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3">
              {t.footer.navTitle}
            </p>
            <button
              type="button"
              onClick={() => scrollTo('how-it-works')}
              className="block text-sm hover:text-white transition-colors"
            >
              {t.nav.how}
            </button>
            <button
              type="button"
              onClick={() => scrollTo('features')}
              className="block text-sm hover:text-white transition-colors"
            >
              {t.nav.features}
            </button>
            <button
              type="button"
              onClick={() => scrollTo('about')}
              className="block text-sm hover:text-white transition-colors"
            >
              {t.nav.about}
            </button>
          </nav>

          <div className="space-y-3.5">
            <p className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
              {t.footer.startTitle}
            </p>
            <button
              type="button"
              onClick={handleStartTalking}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-teal-700 hover:bg-teal-600 text-white text-xs font-semibold transition-colors"
            >
              <Mic className="w-3.5 h-3.5" aria-hidden="true" />
              {t.nav.cta}
            </button>
            <p className="text-xs text-slate-500 leading-relaxed pt-1">
              {t.footer.disclaimer}
            </p>
          </div>
        </div>

        <div className="max-w-6xl mx-auto mt-10 pt-6 border-t border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
          <span>© {new Date().getFullYear()} SevaSetu Awaaz</span>
          <span>मराठी · हिंदी · English</span>
        </div>
      </footer>
    </div>
  );
};

export default SevasetuLanding;
