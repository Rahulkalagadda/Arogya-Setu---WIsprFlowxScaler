import {
  AwaazLanguage,
  ResolvedLanguage,
  SpeakerContext,
  TranscriptDisplayPref,
} from '../types/awaaz';

export interface LanguageOption {
  code: AwaazLanguage;
  nativeLabel: string;
  englishLabel: string;
  subtitle: string;
}

export const AWAAZ_LANGUAGES: LanguageOption[] = [
  {
    code: 'mr',
    nativeLabel: 'मराठी',
    englishLabel: 'Marathi',
    subtitle: 'मराठीत किंवा मराठी-इंग्रजी मिक्समध्ये बोला',
  },
  {
    code: 'hi',
    nativeLabel: 'हिन्दी',
    englishLabel: 'Hindi',
    subtitle: 'हिन्दी में देवनागरी स्क्रिप्ट के साथ बात करें',
  },
  {
    code: 'hinglish',
    nativeLabel: 'Hinglish',
    englishLabel: 'Roman Hindi + English',
    subtitle: 'Hindi spoken naturally with English words in Roman script',
  },
  {
    code: 'en',
    nativeLabel: 'English',
    englishLabel: 'Indian English',
    subtitle: 'Speak naturally in Indian English',
  },
  {
    code: 'auto',
    nativeLabel: 'Auto-detect',
    englishLabel: 'मराठी · हिन्दी · Hinglish · EN',
    subtitle: 'Automatically adapts to what you speak and code-switching',
  },
];

export const TRANSCRIPT_DISPLAY_OPTIONS: Array<{
  code: TranscriptDisplayPref;
  label: string;
}> = [
  { code: 'auto', label: 'Automatic' },
  { code: 'hi', label: 'हिन्दी — Hindi script' },
  { code: 'hinglish', label: 'Hinglish — Roman Hindi' },
  { code: 'mr', label: 'मराठी — Marathi script' },
  { code: 'en', label: 'English' },
];

export const GREETINGS_BY_LANG: Record<ResolvedLanguage, string> = {
  mr: 'नमस्कार! मी सेवासेतू आवाज आहे. तुमची किंवा कुटुंबाची आरोग्याची समस्या तुमच्याच शब्दांत सांगा. मी शांतपणे ऐकून स्पष्ट सारांश तयार करीन.',
  hi: 'नमस्ते! मैं सेवासेतु आवाज़ हूँ। आप अपनी या परिवार की स्वास्थ्य समस्या अपने शब्दों में बताइए। मैं ध्यान से सुनकर आपका स्पष्ट सारांश तैयार करूँगी।',
  en: 'Namaste! I am SevaSetu Awaaz. Please share your health concern in your own words, and I will help organize a clear summary for you.',
};

export const HINGLISH_GREETING =
  'Namaste! Main SevaSetu Awaaz hoon. Aap apni ya parivar ki health problem aaram se bataiye, main sun kar clear summary bana dungi.';

export const AUTO_DETECT_GREETING =
  'नमस्ते! मैं सेवासेतु आवाज़ हूँ। आप मराठी, हिन्दी, Hinglish या English में अपनी स्वास्थ्य समस्या बता सकते हैं।';

export const CONTEXT_LABELS: Record<
  ResolvedLanguage,
  {
    title: string;
    subtitle: string;
    options: Array<{ id: SpeakerContext; title: string; desc: string }>;
    relationPrompt: string;
    relationPlaceholder: string;
    relationSuggestions: string[];
    continueBtn: string;
    skipBtn: string;
  }
> = {
  mr: {
    title: 'तुम्ही कोणासाठी बोलत आहात?',
    subtitle: 'योग्य शब्दांत सारांश तयार करण्यासाठी फक्त आवश्यक माहिती निवडा.',
    options: [
      { id: 'myself', title: 'माझ्या स्वतःसाठी', desc: 'मी माझा स्वतःचा त्रास सांगत आहे' },
      { id: 'family_member', title: 'कुटुंबातील व्यक्तीसाठी', desc: 'आई, वडील, मूल किंवा घरातील व्यक्तीसाठी' },
      { id: 'helping_someone', title: 'मी कोणालातरी मदत करत आहे', desc: 'आशा ताई, काळजीवाहू किंवा मदतनीस म्हणून' },
    ],
    relationPrompt: 'कोणाबद्दल सांगत आहात? (ऐच्छिक)',
    relationPlaceholder: 'उदा. आई, ६ वर्षांचा मुलगा, शेजारी',
    relationSuggestions: ['आई', 'वडील', 'मुलगा', 'मुलगी', 'आजी/आजोबा'],
    continueBtn: 'पुढे चला',
    skipBtn: 'वगळा आणि पुढे जा',
  },
  hi: {
    title: 'आप किसके लिए बोल रहे हैं?',
    subtitle: 'सही संदर्भ में सारांश बनाने के लिए बस इतना चुनें।',
    options: [
      { id: 'myself', title: 'अपने लिए', desc: 'मैं अपनी खुद की परेशानी बता रहा/रही हूँ' },
      { id: 'family_member', title: 'परिवार के सदस्य के लिए', desc: 'माता, पिता, बच्चे या घर के किसी सदस्य के लिए' },
      { id: 'helping_someone', title: 'मैं किसी की मदद कर रहा/रही हूँ', desc: 'आशा कार्यकर्ता, देखभाल करने वाले या सहायक के रूप में' },
    ],
    relationPrompt: 'आप किसके बारे में बता रहे हैं? (वैकल्पिक)',
    relationPlaceholder: 'जैसे: माँ, 6 साल का बेटा, पड़ोसी',
    relationSuggestions: ['माँ', 'पिताजी', 'बेटा', 'बेटी', 'दादा/दादी'],
    continueBtn: 'आगे बढ़ें',
    skipBtn: 'छोड़ें और आगे बढ़ें',
  },
  en: {
    title: 'Who are you speaking for?',
    subtitle: 'This only helps phrase your summary clearly—no personal profile is required.',
    options: [
      { id: 'myself', title: 'Myself', desc: 'I am sharing my own health concern' },
      { id: 'family_member', title: 'A family member', desc: 'Speaking for a parent, child, spouse, or relative' },
      { id: 'helping_someone', title: 'Someone I am helping', desc: 'Assisting as a caregiver, friend, or ASHA worker' },
    ],
    relationPrompt: 'Who is the concern about? (Optional)',
    relationPlaceholder: 'e.g. My mother, 6-year-old son, neighbor',
    relationSuggestions: ['Mother', 'Father', 'Child', 'Spouse', 'Elder'],
    continueBtn: 'Continue',
    skipBtn: 'Skip & continue',
  },
};

export const CONSENT_COPY: Record<
  ResolvedLanguage,
  {
    title: string;
    subtitle: string;
    points: string[];
    agree: string;
    cancel: string;
  }
> = {
  mr: {
    title: 'सुरू करण्यापूर्वी तुमची संमती',
    subtitle: 'तुमची गोपनीयता आणि नियंत्रण नेहमी तुमच्याकडे राहते.',
    points: [
      'तुमची समस्या समजून घेण्यासाठी तुमच्या आवाजावर आणि मजकुरावर प्रक्रिया केली जाते.',
      'बोलणे समजण्यासाठी आवाज व लिखित मजकूर सुरक्षित बाह्य AI सेवेकडे (Groq Cloud) पाठवला जाऊ शकतो.',
      'तुमचा ऑडिओ कायमस्वरूपी साठवला जात नाही; संभाषण डीफॉल्टनुसार तात्पुरते असते.',
      'सारांश जतन करणे (save) पूर्णपणे ऐच्छिक आहे आणि त्यासाठी वेगळी संमती घेतली जाते.',
      'तुम्ही कधीही संभाषण थांबवू शकता किंवा जतन केलेला सारांश डिलीट करू शकता; शेअरिंग नेहमी तुम्हीच सुरू कराल.',
    ],
    agree: 'संमती द्या आणि सुरू करा',
    cancel: 'रद्द करा',
  },
  hi: {
    title: 'शुरू करने से पहले आपकी सहमति',
    subtitle: 'आपकी निजता और डेटा पर पूरा नियंत्रण आपका रहता है।',
    points: [
      'आपकी समस्या समझने के लिए आपकी आवाज़ और बातचीत के टेक्स्ट को प्रोसेस किया जाता है।',
      'स्पीच-टू-टेक्स्ट और सारांश बनाने के लिए आपका ऑडियो/टेक्स्ट बाहरी AI सेवा (Groq Cloud) को भेजा जा सकता है।',
      'आपका ऑडियो स्थायी रूप से सेव नहीं किया जाता, और बातचीत डिफ़ॉल्ट रूप से अस्थायी रहती है।',
      'सारांश सेव करना वैकल्पिक है और इसके लिए अलग से सहमति मांगी जाएगी।',
      'आप कभी भी सत्र रोक सकते हैं या सेव किया गया सारांश हटा सकते हैं; शेयर करना हमेशा आपकी मर्ज़ी से होगा।',
    ],
    agree: 'सहमत हूँ, आगे बढ़ें',
    cancel: 'रद्द करें',
  },
  en: {
    title: 'Before we listen',
    subtitle: 'You stay in complete control of your voice and information.',
    points: [
      'Your audio and transcript are processed solely to understand your health concern and prepare a summary.',
      'Speech and text may be sent to our configured external AI provider (Groq Cloud) for transcription and phrasing.',
      'Your audio is not permanently stored, and conversations are not saved by default.',
      'Saving your confirmed summary later is optional and requires separate consent.',
      'You can stop the session anytime or delete saved summaries; sharing is always initiated by you.',
    ],
    agree: 'Agree and continue',
    cancel: 'Cancel',
  },
};

export const METHOD_COPY: Record<
  ResolvedLanguage,
  {
    title: string;
    subtitle: string;
    liveTitle: string;
    liveBadge: string;
    liveDesc: string;
    liveBullets: string[];
    recordTitle: string;
    recordBadge: string;
    recordDesc: string;
    recordBullets: string[];
  }
> = {
  mr: {
    title: 'तुम्ही कसे बोलू इच्छिता?',
    subtitle: 'थेट बोलणे सुरू करा किंवा छोटा आवाज संदेश रेकॉर्ड करा.',
    liveTitle: 'सेवासेतूसोबत थेट बोला',
    liveBadge: 'मुख्य पर्याय',
    liveDesc: 'अ‍ॅपमध्ये थेट संभाषण सुरू करा आणि आवाजात पुढचे सोपे प्रश्न ऐका.',
    liveBullets: ['नैसर्गिकपणे मराठी, हिन्दी किंवा इंग्लिशमध्ये बोला', 'कधीही थांबा, मध्येच बोला किंवा पुन्हा ऐका'],
    recordTitle: 'आवाज संदेश रेकॉर्ड करा',
    recordBadge: 'पर्यायी मार्ग',
    recordDesc: 'एक छोटा आवाज संदेश रेकॉर्ड करा, मजकूर तपासा आणि पुढे जा.',
    recordBullets: ['प्रथम तुमचे शब्द वाचा आणि हवे ते दुरुस्त करा', 'त्यानंतर तेच प्रश्न आणि सारांश प्रक्रिया सुरू होईल'],
  },
  hi: {
    title: 'आप कैसे बात करना चाहते हैं?',
    subtitle: 'सीधे लाइव बात करें या एक छोटा वॉयस संदेश रिकॉर्ड करें।',
    liveTitle: 'सेवासेतु से बात करें',
    liveBadge: 'मुख्य तरीका',
    liveDesc: 'ऐप में लाइव बातचीत करें और अगले आसान सवाल आवाज़ में सुनें।',
    liveBullets: ['मराठी, हिन्दी या इंडियन इंग्लिश में स्वाभाविक बोलें', 'कभी भी रोकें, बीच में बोलें या जवाब दोबारा सुनें'],
    recordTitle: 'वॉयस संदेश रिकॉर्ड करें',
    recordBadge: 'वैकल्पिक',
    recordDesc: 'एक छोटा वॉयस संदेश रिकॉर्ड करें, टेक्स्ट जांचें और आगे बढ़ें।',
    recordBullets: ['पहले लिखा हुआ टेक्स्ट देखें और जरूरत हो तो सुधारें', 'फिर वही स्पष्टीकरण और सारांश प्रक्रिया चलेगी'],
  },
  en: {
    title: 'How would you like to start?',
    subtitle: 'Choose a live conversation or record a voice message first.',
    liveTitle: 'Talk to SevaSetu',
    liveBadge: 'Recommended',
    liveDesc: 'Start a live in-app voice conversation with gentle spoken follow-ups.',
    liveBullets: ['Speak naturally in Marathi, Hindi, or Indian English', 'Pause, resume, interrupt, or replay any response'],
    recordTitle: 'Record a voice message',
    recordBadge: 'Alternative',
    recordDesc: 'Record a short message, review the transcript, and continue.',
    recordBullets: ['Inspect and edit your transcript before continuing', 'Uses the exact same safety check & summary workflow'],
  },
};

export function getEffectiveLang(
  lang: AwaazLanguage,
  detected?: ResolvedLanguage | 'undetermined'
): ResolvedLanguage {
  if (lang === 'mr' || lang === 'hi' || lang === 'en') return lang;
  if (lang === 'hinglish') return 'hi';
  if (detected === 'mr' || detected === 'hi' || detected === 'en') return detected;
  return 'en';
}
