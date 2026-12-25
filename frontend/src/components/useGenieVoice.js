import { useCallback, useEffect, useRef, useState } from "react";

// No extra paid service. Speech recognition is optional and may be processed
// by the browser vendor. Only the final transcript is inserted into the field.
export function useGenieVoice(onTranscript) {
  const [listening, setListening] = useState(false);
  const [autoRead, setAutoRead] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [notice, setNotice] = useState("");
  const recognition = useRef(null), utterance = useRef(null), mounted = useRef(true);
  const autoReadRef = useRef(false), transcribeRef = useRef(onTranscript);
  transcribeRef.current = onTranscript;
  const Recognition = globalThis.SpeechRecognition || globalThis.webkitSpeechRecognition;
  const recognitionAvailable = Boolean(Recognition && globalThis.isSecureContext);
  const playbackAvailable = Boolean(globalThis.speechSynthesis && globalThis.SpeechSynthesisUtterance);

  const stopListening = useCallback(() => {
    const active = recognition.current;
    recognition.current = null; // invalidate late results after send or unmount
    if (active) { try { active.abort(); } catch {} }
    if (mounted.current) setListening(false);
  }, []);
  const stopSpeaking = useCallback(() => {
    if (utterance.current) {
      utterance.current = null;
      try { globalThis.speechSynthesis?.cancel(); } catch {}
    }
    if (mounted.current) setSpeaking(false);
  }, []);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; stopListening(); stopSpeaking(); };
  }, [stopListening, stopSpeaking]);

  function startListening() {
    if (!recognitionAvailable) { setNotice("Voice input is unavailable in this browser. Type your request instead."); return; }
    if (recognition.current) { stopListening(); setNotice("Microphone stopped."); return; }
    stopSpeaking();
    setNotice("Listening… review the transcript before sending.");
    let active, gotTranscript = false;
    try {
      active = new Recognition(); recognition.current = active;
      active.lang = "en-IN"; active.continuous = false; active.interimResults = false;
      active.onresult = event => {
        if (!mounted.current || recognition.current !== active) return;
        const parts = [];
        for (let i = event.resultIndex; i < event.results.length; i++) {
          if (event.results[i].isFinal) parts.push(event.results[i][0].transcript);
        }
        const spoken = parts.join(" ").trim();
        if (spoken) {
          gotTranscript = true;
          transcribeRef.current(spoken);
          setNotice("Transcript added. Review or edit it, then press Send.");
        }
      };
      active.onerror = event => {
        if (!mounted.current || recognition.current !== active) return;
        recognition.current = null; setListening(false);
        const reason = event.error;
        setNotice(reason === "not-allowed" || reason === "service-not-allowed"
          ? "Microphone permission or speech service unavailable. You can type instead."
          : reason === "no-speech" ? "No speech detected. Try again or type your request."
          : "Voice input could not finish. Try again or type your request.");
      };
      active.onend = () => {
        if (mounted.current && recognition.current === active) {
          recognition.current = null; setListening(false);
          if (!gotTranscript) setNotice("Microphone ended without a transcript. Try again or type.");
        }
      };
      active.start(); setListening(true);
    } catch {
      recognition.current = null; setListening(false);
      setNotice("Microphone could not start. Check browser permissions or type instead.");
    }
  }

  function toggleAutoRead() {
    if (!playbackAvailable) return;
    const enabled = !autoReadRef.current;
    autoReadRef.current = enabled; setAutoRead(enabled);
    if (!enabled) stopSpeaking();
  }
  function speak(text, manual = false) {
    if (!mounted.current || !playbackAvailable || (!manual && !autoReadRef.current) || !text) return;
    stopListening(); stopSpeaking();
    try {
      // Speak the validated user-visible reply, never hidden data or tool output.
      const next = new SpeechSynthesisUtterance(text.replaceAll("₹", "rupees "));
      next.lang = "en-IN"; next.rate = 0.96;
      utterance.current = next; setSpeaking(true);
      next.onend = next.onerror = () => {
        if (mounted.current && utterance.current === next) {
          utterance.current = null; setSpeaking(false);
        }
      };
      globalThis.speechSynthesis.speak(next);
    } catch {
      utterance.current = null; setSpeaking(false);
      setNotice("Spoken replies are unavailable; read the text response instead.");
    }
  }
  return { listening, speaking, autoRead, notice, recognitionAvailable, playbackAvailable,
    startListening, stopListening, stopSpeaking, toggleAutoRead, speak };
}
