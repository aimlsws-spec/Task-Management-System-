declare module "react-speech-recognition" {
  export interface SpeechRecognitionCommand {
    command: string | string[];
    callback: (...args: unknown[]) => void;
    isFuzzyMatch?: boolean;
    matchInterim?: boolean;
    fuzzyMatchingThreshold?: number;
    bestMatchOnly?: boolean;
  }

  export interface SpeechRecognitionHookResult {
    transcript: string;
    interimTranscript: string;
    finalTranscript: string;
    listening: boolean;
    isMicrophoneAvailable: boolean;
    resetTranscript: () => void;
    browserSupportsSpeechRecognition: boolean;
    browserSupportsContinuousListening: boolean;
  }

  export function useSpeechRecognition(options?: {
    transcribing?: boolean;
    clearTranscriptOnListen?: boolean;
    commands?: SpeechRecognitionCommand[];
  }): SpeechRecognitionHookResult;

  const SpeechRecognition: {
    startListening: (options?: { continuous?: boolean; language?: string }) => Promise<void>;
    stopListening: () => Promise<void>;
    abortListening: () => Promise<void>;
    browserSupportsSpeechRecognition: () => boolean;
    browserSupportsContinuousListening: () => boolean;
  };

  export default SpeechRecognition;
}
