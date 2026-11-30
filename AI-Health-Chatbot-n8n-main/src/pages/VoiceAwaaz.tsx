import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useConversationalVoice } from '../hooks/useConversationalVoice';
import { ConversationalModal } from '../components/ConversationalModal';
import { useAuth } from '../contexts/AuthContext';

const VoiceAwaaz: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [language, setLanguage] = useState('auto');
  const [isOpen, setIsOpen] = useState(true);

  const voice = useConversationalVoice({
    language,
    userId: user?.id || 'guest_patient',
  });

  useEffect(() => {
    document.title = 'SevaSetu Awaaz — Voice AI';
    voice.startConversation('auto', true);
    return () => {
      voice.stopConversation();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleClose = () => {
    voice.stopConversation();
    setIsOpen(false);
    navigate('/');
  };

  return (
    <div className="min-h-screen bg-slate-100">
      <ConversationalModal
        isOpen={isOpen}
        onClose={handleClose}
        status={voice.status}
        transcript={voice.transcript}
        audioLevel={voice.audioLevel}
        engine={voice.engine}
        ttsEngine={voice.ttsEngine}
        language={language}
        detectedLanguage={voice.detectedLanguage}
        lastLatencyMs={voice.lastLatencyMs}
        isMuted={voice.isMuted}
        voicePreference={voice.voicePreference}
        onVoicePreferenceChange={voice.setVoicePreference}
        onToggleMute={voice.toggleMute}
        onReplayTurn={(text, lang) => voice.speakResponse(text, lang)}
        onSendQuickPrompt={(text, lang) => voice.submitTextPrompt(text, lang)}
        onConfirmClinicSummary={voice.confirmAndSendToClinic}
        onRefreshHandoff={voice.refreshClinicHandoff}
        turns={voice.turns}
        micError={voice.micError}
        silenceHint={voice.silenceHint}
        isEmergency={voice.isEmergency}
        emergencyFacility={voice.emergencyFacility}
        intakeSummary={voice.intakeSummary}
        clinicHandoff={voice.clinicHandoff}
        isProcessingLocked={voice.isProcessingLocked}
        groqConfigured={voice.groqConfigured}
        onLanguageChange={(nextLang) => {
          setLanguage(nextLang);
          if (voice.isSessionActive) {
            voice.updateLanguageMidSession(nextLang);
          }
        }}
        onBargeIn={voice.bargeIn}
        onTriggerFinish={voice.triggerFinishSpeech}
        onRetryMic={() => voice.startConversation(language, false)}
      />
    </div>
  );
};

export default VoiceAwaaz;
