import React, { useEffect, useState } from 'react';
import { AwaazHeader } from '../components/awaaz/AwaazHeader';
import { WelcomeStage } from '../components/awaaz/WelcomeStage';
import { LanguageStage } from '../components/awaaz/LanguageStage';
import { ContextStage } from '../components/awaaz/ContextStage';
import { StartMethodStage } from '../components/awaaz/StartMethodStage';
import { ConsentStage } from '../components/awaaz/ConsentStage';
import { VoiceConversationStage } from '../components/awaaz/VoiceConversationStage';
import { RecordMessageStage } from '../components/awaaz/RecordMessageStage';
import { EmergencyScreen } from '../components/awaaz/EmergencyScreen';
import { SummaryReviewStage } from '../components/awaaz/SummaryReviewStage';
import { ConfirmedSummaryStage } from '../components/awaaz/ConfirmedSummaryStage';
import { HowItWorksDialog } from '../components/awaaz/HowItWorksDialog';
import { SavedSummariesDrawer } from '../components/awaaz/SavedSummariesDrawer';
import { useAwaazVoice } from '../hooks/useAwaazVoice';
import { API_CONFIG_ERROR, awaazApi, ProcessTurnResponse } from '../services/awaazApi';
import { getEffectiveLang } from '../data/awaazCopy';
import {
  AwaazLanguage,
  EmergencyInfo,
  JourneyStage,
  ProviderStatus,
  ResolvedLanguage,
  SavedSummaryRecord,
  SpeakerContext,
  StartMethod,
  StructuredExtraction,
  TranscriptDisplayPref,
} from '../types/awaaz';

interface VoiceAwaazProps {
  initialStage?: JourneyStage;
}

export const VoiceAwaaz: React.FC<VoiceAwaazProps> = ({ initialStage = 'welcome' }) => {
  const [stage, setStage] = useState<JourneyStage>(initialStage);
  const [sessionId, setSessionId] = useState<string>(() => `awaaz_${Date.now()}`);
  const [language, setLanguage] = useState<AwaazLanguage>('auto');
  const [transcriptDisplayPref, setTranscriptDisplayPref] = useState<TranscriptDisplayPref>('auto');
  const [speakerContext, setSpeakerContext] = useState<SpeakerContext>('myself');
  const [subjectLabel, setSubjectLabel] = useState<string>('');
  const [startMethod, setStartMethod] = useState<StartMethod>('live_voice');
  const [consentGranted, setConsentGranted] = useState<boolean>(false);
  const [emergency, setEmergency] = useState<EmergencyInfo | null>(null);
  const [providers, setProviders] = useState<ProviderStatus | null>(null);
  const [savedSummaries, setSavedSummaries] = useState<SavedSummaryRecord[]>([]);
  const [isHowItWorksOpen, setIsHowItWorksOpen] = useState(false);
  const [isSavedOpen, setIsSavedOpen] = useState(false);

  const voice = useAwaazVoice({
    language,
    transcriptDisplayPref,
    speakerContext,
    subjectLabel,
    consentGranted,
    onEmergencyDetected: (info) => {
      setEmergency(info);
      setStage('emergency');
    },
  });

  useEffect(() => {
    document.title = 'SevaSetu Awaaz — Speak Naturally. Be Understood.';
    void awaazApi.getProviders().then(setProviders);
    void awaazApi.getSavedSummaries().then(setSavedSummaries);
  }, []);

  const resolvedLang: ResolvedLanguage = getEffectiveLang(
    language,
    voice.sessionLanguageState.response_language || voice.detectedLanguage
  );

  const handleLanguageChange = (nextLang: AwaazLanguage) => {
    setLanguage(nextLang);
    if (nextLang === 'hinglish') {
      setTranscriptDisplayPref('hinglish');
      void voice.applyTranscriptDisplayPref('hinglish');
    } else if (nextLang === 'hi' || nextLang === 'mr' || nextLang === 'en') {
      setTranscriptDisplayPref('auto');
      void voice.applyTranscriptDisplayPref('auto');
    }
    voice.switchLanguageMidSession(nextLang);
  };

  const handleDisplayPrefChange = (pref: TranscriptDisplayPref) => {
    setTranscriptDisplayPref(pref);
    void voice.applyTranscriptDisplayPref(pref);
  };

  const handleConsentAgree = () => {
    setConsentGranted(true);
    if (startMethod === 'live_voice') {
      setStage('conversation');
      setTimeout(() => {
        void voice.startConversation(true);
      }, 30);
    } else {
      setStage('record');
    }
  };

  const handleResetJourney = () => {
    voice.stopConversation();
    voice.setBookingMode(false);
    voice.setTurns([]);
    voice.setDraftSummary('');
    voice.setStructuredExtraction({
      speaker_context: 'myself',
      subject_label: null,
      reported_symptoms: [],
      duration: null,
      severity_or_context: null,
      medications_mentioned: [],
      uncertain_fields: [],
      missing_fields: ['main_concern'],
      user_confirmed: false,
    });
    setConsentGranted(false);
    setEmergency(null);
    setSubjectLabel('');
    setSpeakerContext('myself');
    setSessionId(`awaaz_${Date.now()}`);
    setStage('welcome');
  };

  const handleRecordToConversation = (userText: string, res: ProcessTurnResponse) => {
    const respLang = res.response_language || res.detected_language;
    if (res.session_language_state) {
      voice.setSessionLanguageState(res.session_language_state);
    }
    voice.setStructuredExtraction(res.structured_extraction);
    if (res.summary_text) voice.setDraftSummary(res.summary_text);
    voice.setTurns([
      {
        id: `u_${Date.now()}`,
        role: 'user',
        text: userText,
        originalText: res.original_text || userText,
        language: res.detected_language,
        script: res.transcript_script,
        timestamp: new Date().toISOString(),
        appliedCorrections: res.applied_corrections,
        uncertainTerms: res.uncertain_terms,
      },
      {
        id: `a_${Date.now() + 1}`,
        role: 'assistant',
        text: res.assistant_reply,
        language: respLang,
        ttsLanguage: res.tts_language || respLang,
        script: res.transcript_script,
        timestamp: new Date().toISOString(),
      },
    ]);
    setStage('conversation');
    setTimeout(() => {
      void voice.startConversation(false);
      setTimeout(() => {
        void voice.speakText(res.assistant_reply, res.tts_language || respLang, false);
      }, 200);
    }, 50);
  };

  const handleRecordToSummary = (
    summaryText: string,
    structured: StructuredExtraction,
    userText: string
  ) => {
    voice.setTurns([
      {
        id: `u_${Date.now()}`,
        role: 'user',
        text: userText,
        originalText: userText,
        language: resolvedLang,
        timestamp: new Date().toISOString(),
      },
    ]);
    voice.setStructuredExtraction(structured);
    voice.setDraftSummary(summaryText);
    setStage('summary');
  };

  const formatBookedAppointmentSummary = (
    bk: NonNullable<typeof voice.bookingState>,
    lang: ResolvedLanguage
  ): string => {
    const br = bk.booking_result;
    if (!br) return '';
    const hosp = bk.selected_hospital?.name || 'Hospital';
    const dept = bk.selected_department || br.department || '';
    const doc = br.doctor_name || bk.selected_doctor?.name || '';
    const demo = br.is_demo_simulated ? ' (DEMO ONLY)' : '';
    if (lang === 'mr') {
      return `बुक केलेली अपॉइंटमेंट${demo}: संदर्भ क्रमांक ${br.reference}, रुग्णालय ${hosp}${dept ? ` (${dept})` : ''}, डॉक्टर ${doc}, तारीख ${br.date}, वेळ ${br.start}, रुग्ण ${br.patient_name || bk.patient_name || ''}.`;
    }
    if (lang === 'hi') {
      return `बुक किया गया अपॉइंटमेंट${demo}: रेफरेंस ${br.reference}, अस्पताल ${hosp}${dept ? ` (${dept})` : ''}, डॉक्टर ${doc}, तारीख ${br.date}, समय ${br.start}, मरीज ${br.patient_name || bk.patient_name || ''}.`;
    }
    return `Booked Appointment${demo}: Reference ${br.reference}, Hospital ${hosp}${dept ? ` (${dept})` : ''}, Doctor ${doc}, Date ${br.date} at ${br.start}, Patient ${br.patient_name || bk.patient_name || ''}.`;
  };

  const handleOpenSummaryReview = async () => {
    voice.stopConversation();
    const hasBooked = voice.bookingState?.step === 'booked' && Boolean(voice.bookingState.booking_result);
    const bookedLine =
      hasBooked && voice.bookingState
        ? formatBookedAppointmentSummary(voice.bookingState, resolvedLang)
        : '';

    if (voice.turns.some((t) => t.role === 'user')) {
      try {
        const res = await awaazApi.summarize({
          turns: voice.turns.map((t) => ({ role: t.role, text: t.originalText || t.text })),
          language,
          transcript_display_pref: transcriptDisplayPref,
          session_language_state: voice.sessionLanguageState,
          speaker_context: speakerContext,
          subject_label: subjectLabel || null,
          consent_granted: consentGranted,
        });
        if (res.is_emergency) {
          setEmergency(res.emergency);
          setStage('emergency');
          return;
        }
        voice.setStructuredExtraction(res.structured_extraction);
        const hasClinicalFacts =
          (res.structured_extraction?.reported_symptoms?.length || 0) > 0 ||
          Boolean(res.structured_extraction?.duration?.value);
        if (bookedLine && !hasClinicalFacts) {
          voice.setDraftSummary(bookedLine);
        } else if (bookedLine && res.summary_text) {
          voice.setDraftSummary(`${res.summary_text}\n\n${bookedLine}`);
        } else {
          voice.setDraftSummary(res.summary_text);
        }
      } catch {
        if (bookedLine) {
          voice.setDraftSummary(bookedLine);
        }
      }
    } else if (bookedLine) {
      voice.setDraftSummary(bookedLine);
    }
    setStage('summary');
  };

  const handleDeleteSaved = async (id: string) => {
    const ok = await awaazApi.deleteSavedSummary(id);
    if (ok) {
      setSavedSummaries((prev) => prev.filter((s) => s.id !== id));
    }
  };

  return (
    <div dir="ltr" className="min-h-screen bg-slate-50 text-slate-900">
      <AwaazHeader
        stage={stage}
        language={language}
        savedCount={savedSummaries.length}
        onLanguageChange={handleLanguageChange}
        onOpenHowItWorks={() => setIsHowItWorksOpen(true)}
        onOpenSaved={() => setIsSavedOpen(true)}
        onResetJourney={handleResetJourney}
      />

      <main className="mx-auto w-full max-w-4xl px-4 py-4 sm:px-6">
        {API_CONFIG_ERROR && (
          <div
            role="alert"
            className="mb-4 rounded-2xl border border-red-300 bg-red-50 p-4 text-sm font-medium text-red-900"
          >
            {API_CONFIG_ERROR}
          </div>
        )}
        {stage === 'welcome' && (
          <WelcomeStage
            onStartSpeaking={() => {
              voice.setBookingMode(false);
              setStage('language');
            }}
            onStartBooking={() => {
              voice.setBookingMode(true);
              setStage('language');
            }}
            onLearnHowItWorks={() => setIsHowItWorksOpen(true)}
          />
        )}

        {stage === 'language' && (
          <LanguageStage
            selectedLanguage={language}
            onSelect={(lang) => {
              handleLanguageChange(lang);
              setStage('context');
            }}
            onBack={() => setStage('welcome')}
          />
        )}

        {stage === 'context' && (
          <ContextStage
            language={language}
            speakerContext={speakerContext}
            subjectLabel={subjectLabel}
            onChangeContext={setSpeakerContext}
            onChangeSubjectLabel={setSubjectLabel}
            onContinue={() => setStage('method')}
            onBack={() => setStage('language')}
          />
        )}

        {stage === 'method' && (
          <StartMethodStage
            language={language}
            onSelectMethod={(method) => {
              setStartMethod(method);
              setStage('consent');
            }}
            onBack={() => setStage('context')}
          />
        )}

        {stage === 'consent' && (
          <ConsentStage
            language={language}
            onAgree={handleConsentAgree}
            onCancel={() => setStage('method')}
          />
        )}

        {stage === 'conversation' && (
          <VoiceConversationStage
            voiceState={voice.voiceState}
            liveTranscript={voice.liveTranscript}
            turns={voice.turns}
            language={language}
            transcriptDisplayPref={transcriptDisplayPref}
            sessionLanguageState={voice.sessionLanguageState}
            detectedLanguage={voice.detectedLanguage}
            audioLevel={voice.audioLevel}
            sttProvider={voice.sttProvider}
            ttsProvider={voice.ttsProvider}
            errorMessage={voice.errorMessage}
            silenceHint={voice.silenceHint}
            structuredExtraction={voice.structuredExtraction}
            readyForSummary={voice.readyForSummary}
            bookingMode={voice.bookingMode}
            bookingState={voice.bookingState}
            medoraError={voice.medoraError}
            onBookingAction={(act, val) => void voice.performBookingAction(act, val)}
            onToggleBookingMode={() => {
              voice.setBookingMode(true);
              void voice.submitTextTurn('I want to book a doctor appointment');
            }}
            onLanguageChange={handleLanguageChange}
            onTranscriptDisplayPrefChange={handleDisplayPrefChange}
            onPause={voice.pauseConversation}
            onResume={voice.resumeConversation}
            onStopConversation={() => {
              voice.stopConversation();
              if (voice.turns.some((t) => t.role === 'user')) {
                void handleOpenSummaryReview();
              } else {
                setStage('method');
              }
            }}
            onInterrupt={voice.interruptAssistant}
            onReplayLast={(txt, lang) => voice.replayLastResponse(txt, lang)}
            onSendSpeechNow={voice.triggerFinishSpeech}
            onRetryMic={() => void voice.startConversation(false)}
            onSubmitText={(txt) => void voice.submitTextTurn(txt)}
            onEditTurn={(id, txt) => void voice.editTurnAndReprocess(id, txt)}
            onGoToSummary={() => void handleOpenSummaryReview()}
          />
        )}

        {stage === 'record' && (
          <RecordMessageStage
            language={language}
            transcriptDisplayPref={transcriptDisplayPref}
            speakerContext={speakerContext}
            subjectLabel={subjectLabel}
            consentGranted={consentGranted}
            onTranscriptDisplayPrefChange={handleDisplayPrefChange}
            onBack={() => setStage('method')}
            onEmergencyDetected={(info) => {
              setEmergency(info);
              setStage('emergency');
            }}
            onProceedToConversation={handleRecordToConversation}
            onProceedToSummary={handleRecordToSummary}
          />
        )}

        {stage === 'emergency' && emergency && (
          <EmergencyScreen
            emergency={emergency}
            language={resolvedLang}
            onReplayGuidance={() => {
              if (emergency.voice_override_response) {
                void voice.speakText(emergency.voice_override_response, resolvedLang, false);
              }
            }}
            onReturnSafely={handleResetJourney}
          />
        )}

        {stage === 'summary' && (
          <SummaryReviewStage
            language={resolvedLang}
            summaryText={voice.draftSummary}
            structured={voice.structuredExtraction}
            bookingState={voice.bookingState}
            onUpdateSummaryText={voice.setDraftSummary}
            onUpdateStructured={voice.setStructuredExtraction}
            onReplayDraft={() => void voice.speakText(voice.draftSummary, resolvedLang, false)}
            onStopAudio={voice.stopAudioPlayback}
            onBackToVoice={() => {
              voice.stopAudioPlayback();
              setStage('conversation');
              setTimeout(() => void voice.startConversation(false), 50);
            }}
            onRestart={handleResetJourney}
            onConfirm={() => {
              voice.stopAudioPlayback();
              setStage('confirmed');
            }}
          />
        )}

        {stage === 'confirmed' && (
          <ConfirmedSummaryStage
            sessionId={sessionId}
            language={resolvedLang}
            speakerContext={speakerContext}
            subjectLabel={subjectLabel}
            confirmedSummary={voice.draftSummary}
            structured={voice.structuredExtraction}
            bookingState={voice.bookingState}
            turns={voice.turns}
            onReplaySummary={() => void voice.speakText(voice.draftSummary, resolvedLang, false)}
            onSaved={(rec) => {
              setSavedSummaries((prev) => [rec, ...prev.filter((r) => r.id !== rec.id)]);
            }}
            onStartNew={handleResetJourney}
          />
        )}
      </main>

      <HowItWorksDialog
        isOpen={isHowItWorksOpen}
        providers={providers}
        onClose={() => setIsHowItWorksOpen(false)}
      />

      <SavedSummariesDrawer
        isOpen={isSavedOpen}
        summaries={savedSummaries}
        onClose={() => setIsSavedOpen(false)}
        onDelete={handleDeleteSaved}
        onReplay={(txt, lang) => void voice.speakText(txt, lang, false)}
      />
    </div>
  );
};

export default VoiceAwaaz;
