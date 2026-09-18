import { useEffect, useRef, useState } from "react";
import { RecaptchaVerifier, signInWithPhoneNumber, type ConfirmationResult } from "firebase/auth";
import { isFirebasePhoneAuthConfigured, getFirebaseAuth } from "../../lib/firebase";
import { CheckCircle, Loader2, ShieldCheck } from "lucide-react";

interface Props {
  /** Raw phone input from the borrower form -- normalized to E.164 before sending. */
  phone: string;
  verified: boolean;
  onVerified: (idToken: string) => void;
  onReset: () => void;
}

function toE164(raw: string): string | null {
  const digits = raw.replace(/\D/g, "");
  if (!digits) return null;
  // Zambian numbers: 9 local digits, or 0-prefixed (10), or 260-prefixed (12).
  const last9 = digits.slice(-9);
  if (last9.length !== 9) return null;
  return `+260${last9}`;
}

export function PhoneOtpVerify({ phone, verified, onVerified, onReset }: Props) {
  const [stage, setStage] = useState<"idle" | "sending" | "sent" | "verifying">("idle");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const confirmationRef = useRef<ConfirmationResult | null>(null);
  const recaptchaContainerId = "phone-otp-recaptcha";

  useEffect(() => {
    // Reset the flow if the phone number changes after a code was requested.
    setStage("idle");
    setCode("");
    setError(null);
    confirmationRef.current = null;
  }, [phone]);

  if (!isFirebasePhoneAuthConfigured()) {
    return null;
  }

  const e164 = toE164(phone);

  async function sendCode() {
    if (!e164) {
      setError("Enter a valid Zambian phone number first.");
      return;
    }
    setError(null);
    setStage("sending");
    try {
      const auth = getFirebaseAuth();
      const verifier = new RecaptchaVerifier(auth, recaptchaContainerId, { size: "invisible" });
      confirmationRef.current = await signInWithPhoneNumber(auth, e164, verifier);
      setStage("sent");
    } catch (e: any) {
      setError(e?.message || "Failed to send verification code.");
      setStage("idle");
    }
  }

  async function verifyCode() {
    if (!confirmationRef.current || code.trim().length < 4) return;
    setError(null);
    setStage("verifying");
    try {
      const result = await confirmationRef.current.confirm(code.trim());
      const idToken = await result.user.getIdToken();
      onVerified(idToken);
    } catch (e: any) {
      setError(e?.message || "Invalid code. Please try again.");
      setStage("sent");
    }
  }

  if (verified) {
    return (
      <div className="flex items-center gap-2 text-xs text-safe mt-2">
        <CheckCircle className="w-3.5 h-3.5" />
        Phone ownership verified via OTP
        <button type="button" onClick={onReset} className="underline text-text-muted hover:text-text-primary ml-2">
          Reset
        </button>
      </div>
    );
  }

  return (
    <div className="mt-2">
      <div id={recaptchaContainerId} />
      {stage === "idle" && (
        <button
          type="button"
          onClick={sendCode}
          disabled={!e164}
          className="flex items-center gap-1.5 text-xs text-info hover:text-info/80 disabled:opacity-40 disabled:cursor-not-allowed"
        >
          <ShieldCheck className="w-3.5 h-3.5" />
          Verify phone ownership via SMS code
        </button>
      )}
      {stage === "sending" && (
        <p className="flex items-center gap-1.5 text-xs text-text-muted">
          <Loader2 className="w-3.5 h-3.5 animate-spin" /> Sending code...
        </p>
      )}
      {(stage === "sent" || stage === "verifying") && (
        <div className="flex items-center gap-2">
          <input
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="6-digit code"
            className="px-2 py-1.5 bg-elevated text-text-primary text-xs outline-none focus:ring-1 focus:ring-fraud w-28"
          />
          <button
            type="button"
            onClick={verifyCode}
            disabled={stage === "verifying" || code.trim().length < 4}
            className="text-xs text-info hover:text-info/80 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {stage === "verifying" ? "Verifying..." : "Confirm"}
          </button>
        </div>
      )}
      {error && <p className="text-xs text-fraud mt-1">{error}</p>}
    </div>
  );
}
