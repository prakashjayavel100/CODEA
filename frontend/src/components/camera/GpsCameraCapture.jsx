import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Clock,
  FlaskConical,
  Lock,
  MapPin,
  RefreshCw,
  Upload,
  X,
} from "lucide-react";
import { formatCoords, getBestEffortCurrentPosition, haversineMeters } from "../../utils/geo";

const ALLOW_TEST_UPLOAD = String(import.meta.env.VITE_ALLOW_TEST_UPLOAD || "").toLowerCase() === "true";
const ACCEPTED_TEST_TYPES = ["image/jpeg", "image/png", "image/webp"];

function getGeolocationErrorMessage(err) {
  if (!err) return "Unable to retrieve GPS location.";
  if (err.code === 1) {
    return "Location permission was denied. Please allow GPS access in your browser and try again.";
  }
  if (err.code === 2) {
    return "GPS position is currently unavailable on this device. Move outdoors or check device location services.";
  }
  if (err.code === 3) {
    return "GPS request timed out. Please step into an open area and capture again.";
  }
  return "Failed to acquire GPS coordinates.";
}

function getCameraErrorMessage(err) {
  if (!err) return "Camera could not be accessed.";
  if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
    return "Camera permission was denied. File upload is disabled for verification integrity — please allow camera access in your browser settings.";
  }
  if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
    return "No camera device was detected on this device. An active camera is required to submit real-world activity proof.";
  }
  if (err.name === "NotReadableError") {
    return "Your camera is currently in use by another application. Close the other app and try again.";
  }
  return "Unable to start camera stream. Ensure you are using localhost or HTTPS.";
}

function formatCountdown(seconds) {
  const safe = Math.max(0, Number(seconds) || 0);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function CaptureCard({
  title,
  stepBadge,
  capture,
  collegeLocation,
  onOpenCamera,
  onRetake,
  testModeEnabled,
  onSelectTestFile,
  lockedMessage = "",
  lockSummary = "",
  disabled,
}) {
  const distanceFromCollege =
    capture && collegeLocation
      ? haversineMeters(
          collegeLocation.latitude,
          collegeLocation.longitude,
          capture.latitude,
          capture.longitude
        )
      : null;

  const allowedRadius = collegeLocation?.allowed_radius_meters || 300;
  const maxAccuracyLimit = collegeLocation?.max_gps_accuracy_meters ?? 150;
  const insideGeofence = distanceFromCollege != null ? distanceFromCollege <= allowedRadius : null;

  return (
    <div className="rounded-xl border border-sage-border bg-white p-4 flex flex-col justify-between space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-wide text-forest">
            {stepBadge}
          </span>
          <h3 className="font-display font-bold text-ink text-base">{title}</h3>
        </div>
        {capture ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-semibold text-forest">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Captured
          </span>
        ) : (
          <span className="rounded-full bg-sage px-2.5 py-0.5 text-[11px] font-semibold text-sage-muted">
            Required
          </span>
        )}
      </div>

      {capture ? (
        <div className="space-y-3">
          <div className="relative rounded-xl overflow-hidden border border-sage-border bg-sage/30 h-48">
            <img
              src={capture.previewUrl}
              alt={title}
              className="h-full w-full object-cover"
            />
          </div>

          <div className="rounded-lg bg-cream border border-sage-border p-3 text-xs space-y-1.5">
            {lockSummary && (
              <div className="flex items-center justify-between gap-2 pb-1.5 border-b border-sage-border text-forest font-semibold">
                <span className="inline-flex items-center gap-1">
                  <Lock className="h-3.5 w-3.5" />
                  {lockSummary}
                </span>
              </div>
            )}
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-ink inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-forest" />
                GPS Coordinates
              </span>
              <span className="font-mono text-ink">
                {formatCoords(capture.latitude, capture.longitude)}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2 text-sage-muted">
              <span>GPS Accuracy</span>
              <span
                className={
                  capture.accuracy != null && capture.accuracy > maxAccuracyLimit
                    ? "font-semibold text-amber-700"
                    : "font-medium text-forest"
                }
              >
                {capture.accuracy != null
                  ? `±${Math.round(capture.accuracy)} m (${
                      capture.accuracy <= maxAccuracyLimit ? "OK" : `>${Math.round(maxAccuracyLimit)}m`
                    })`
                  : "N/A"}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2 text-sage-muted">
              <span>Captured At</span>
              <span>{new Date(capture.timestamp).toLocaleTimeString()}</span>
            </div>
            {distanceFromCollege != null && (
              <div className="flex items-center justify-between gap-2 pt-1 border-t border-sage-border">
                <span className="font-medium text-ink">Campus Geofence</span>
                <span
                  className={`font-semibold ${
                    insideGeofence ? "text-forest" : "text-red-700"
                  }`}
                >
                  {distanceFromCollege} m ({insideGeofence ? "Inside" : "Outside"} {Math.round(allowedRadius)}m)
                </span>
              </div>
            )}
          </div>

          <div className="flex flex-col gap-2">
            <button
              type="button"
              disabled={disabled}
              onClick={onRetake}
              className="eco-btn-secondary w-full text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retake {title}
            </button>
            {ALLOW_TEST_UPLOAD && testModeEnabled && (
              <label className="eco-btn-secondary w-full text-xs cursor-pointer justify-center border-dashed border-forest/40 text-forest">
                <Upload className="h-3.5 w-3.5" />
                <span>Replace with Test File</span>
                <input
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  disabled={disabled}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    if (f) onSelectTestFile(f);
                  }}
                  className="hidden"
                />
              </label>
            )}
          </div>
        </div>
      ) : (
        <div
          className={`rounded-xl border-2 border-dashed p-6 text-center space-y-3 ${
            lockedMessage
              ? "border-amber-200 bg-amber-50/40 opacity-85"
              : "border-sage-border bg-cream/70"
          }`}
        >
          {lockedMessage ? (
            <Lock className="h-8 w-8 text-amber-700 mx-auto" />
          ) : (
            <Camera className="h-8 w-8 text-forest/75 mx-auto" />
          )}
          <p className="text-xs text-sage-muted leading-relaxed">
            {lockedMessage || "Capture live GPS photo"}
          </p>
          <button
            type="button"
            disabled={disabled || Boolean(lockedMessage)}
            onClick={onOpenCamera}
            className="eco-btn-primary w-full text-xs disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Camera className="h-4 w-4" />
            Open GPS Camera
          </button>
          {ALLOW_TEST_UPLOAD && testModeEnabled && (
            <label
              className={`eco-btn-secondary w-full text-xs justify-center border-dashed border-forest/45 text-forest ${
                disabled || Boolean(lockedMessage)
                  ? "opacity-50 cursor-not-allowed pointer-events-none"
                  : "cursor-pointer"
              }`}
            >
              <Upload className="h-3.5 w-3.5" />
              <span>Upload Test Photo</span>
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                disabled={disabled || Boolean(lockedMessage)}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) onSelectTestFile(f);
                }}
                className="hidden"
              />
            </label>
          )}
        </div>
      )}
    </div>
  );
}

export default function GpsCameraCapture({
  beforeCapture,
  afterCapture,
  onCaptureBefore,
  onCaptureAfter,
  onRetakeBefore,
  activeLock = null,
  remainingSeconds = 0,
  lockingSpot = false,
  lockError = "",
  collegeLocation,
  disabled = false,
}) {
  const [activeSlot, setActiveSlot] = useState(null); // "before" | "after" | null
  const [capturingGps, setCapturingGps] = useState(false);
  const [testModeEnabled, setTestModeEnabled] = useState(false);
  const [loadingSlot, setLoadingSlot] = useState(null);
  const [hardwareError, setHardwareError] = useState("");
  const [accuracyWarning, setAccuracyWarning] = useState("");

  const videoRef = useRef(null);
  const streamRef = useRef(null);

  const stopStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setActiveSlot(null);
    setCapturingGps(false);
  };

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  const startCameraFor = async (slot) => {
    setHardwareError("");
    setAccuracyWarning("");

    if (!navigator.mediaDevices?.getUserMedia) {
      setHardwareError(
        "Your browser does not support live camera access. Please use a modern browser on HTTPS or localhost."
      );
      return;
    }
    if (!navigator.geolocation) {
      setHardwareError(
        "Geolocation is not supported by this browser. GPS coordinates are required for activity verification."
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      streamRef.current = stream;
      setActiveSlot(slot);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      }, 40);
    } catch (err) {
      setHardwareError(getCameraErrorMessage(err));
    }
  };

  const capturePhotoWithGps = () => {
    const video = videoRef.current;
    if (!video || !activeSlot) return;

    setHardwareError("");
    setAccuracyWarning("");
    setCapturingGps(true);

    // 1. Freeze frame from live camera feed
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    canvas.toBlob(
      (blob) => {
        if (!blob) {
          setCapturingGps(false);
          setHardwareError("Failed to capture image frame from camera.");
          return;
        }

        // 2. Request fresh GPS fix (high accuracy first, automatic Wi-Fi/network fallback)
        getBestEffortCurrentPosition()
          .then(async (pos) => {
            const { latitude, longitude, accuracy, timestamp } = pos;
            const file = new File([blob], `${activeSlot}-${Date.now()}.jpg`, {
              type: "image/jpeg",
            });
            const previewUrl = URL.createObjectURL(blob);

            const maxAccuracyLimit = collegeLocation?.max_gps_accuracy_meters ?? 150;
            if (accuracy != null && accuracy > maxAccuracyLimit) {
              setAccuracyWarning(
                `GPS accuracy reported as ±${Math.round(accuracy)} m (campus limit is ${Math.round(
                  maxAccuracyLimit
                )} m). Move closer to an open window or outdoors for stronger signal if verification fails.`
              );
            }

            const payload = {
              file,
              previewUrl,
              latitude,
              longitude,
              accuracy: accuracy ?? null,
              timestamp,
            };

            if (activeSlot === "before") {
              stopStream();
              await onCaptureBefore(payload);
            } else {
              onCaptureAfter(payload);
              stopStream();
            }
          })
          .catch((geoErr) => {
            setCapturingGps(false);
            setHardwareError(geoErr?.message || getGeolocationErrorMessage(geoErr));
          });
      },
      "image/jpeg",
      0.9
    );
  };

  const handleTestFileUpload = (slot, file) => {
    setHardwareError("");
    setAccuracyWarning("");

    if (!ACCEPTED_TEST_TYPES.includes(file.type)) {
      setHardwareError("Unsupported file type. Please choose a JPG, PNG, or WEBP image.");
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      setHardwareError("Test image exceeds the 8 MB upload limit.");
      return;
    }

    setLoadingSlot(slot);
    const previewUrl = URL.createObjectURL(file);
    const commitPayload = async (latitude, longitude, accuracy, timestamp) => {
      const maxAccuracyLimit = collegeLocation?.max_gps_accuracy_meters ?? 150;
      if (accuracy != null && accuracy > maxAccuracyLimit) {
        setAccuracyWarning(
          `GPS accuracy reported as ±${Math.round(accuracy)} m (campus limit is ${Math.round(maxAccuracyLimit)} m).`
        );
      }
      const payload = {
        file,
        previewUrl,
        latitude,
        longitude,
        accuracy: accuracy ?? null,
        timestamp,
      };
      if (slot === "before") {
        setLoadingSlot(null);
        await onCaptureBefore(payload);
      } else {
        if (afterCapture?.previewUrl) URL.revokeObjectURL(afterCapture.previewUrl);
        onCaptureAfter(payload);
        setLoadingSlot(null);
      }
    };

    if (typeof navigator !== "undefined" && navigator.geolocation) {
      getBestEffortCurrentPosition()
        .then((pos) => {
          commitPayload(
            pos.latitude,
            pos.longitude,
            pos.accuracy ?? 25,
            pos.timestamp || new Date().toISOString()
          );
        })
        .catch(() => {
          if (collegeLocation?.latitude != null && collegeLocation?.longitude != null) {
            setAccuracyWarning(
              "Device GPS unavailable during Testing Mode — attached registered campus coordinates for AI model evaluation."
            );
            commitPayload(
              Number(collegeLocation.latitude),
              Number(collegeLocation.longitude),
              15,
              new Date().toISOString()
            );
          } else {
            URL.revokeObjectURL(previewUrl);
            setLoadingSlot(null);
            setHardwareError("Could not read GPS location for test upload.");
          }
        });
    } else if (collegeLocation?.latitude != null && collegeLocation?.longitude != null) {
      commitPayload(
        Number(collegeLocation.latitude),
        Number(collegeLocation.longitude),
        15,
        new Date().toISOString()
      );
    } else {
      URL.revokeObjectURL(previewUrl);
      setLoadingSlot(null);
      setHardwareError("Geolocation is unavailable.");
    }
  };

  return (
    <div className="space-y-4">
      {ALLOW_TEST_UPLOAD && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-xs">
          <div className="flex items-center gap-2 text-amber-900">
            <FlaskConical className="h-4 w-4 text-amber-700 shrink-0" />
            <span>
              <strong>Temporary Model Testing Option:</strong> Upload Before/After images to test Qwen AI evaluation without live camera capture.
            </span>
          </div>
          <button
            type="button"
            disabled={disabled || Boolean(loadingSlot)}
            onClick={() => setTestModeEnabled((prev) => !prev)}
            className={`rounded-lg px-3 py-1.5 font-semibold border transition-colors ${
              testModeEnabled
                ? "bg-forest text-white border-forest"
                : "bg-white text-ink border-sage-border hover:bg-sage"
            }`}
          >
            {testModeEnabled ? "Hide Upload Buttons" : "Enable Test Upload"}
          </button>
        </div>
      )}

      {(hardwareError || lockError) && (
        <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{lockError || hardwareError}</span>
        </div>
      )}

      {beforeCapture && activeLock && (
        <div
          className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-xs ${
            remainingSeconds > 0
              ? "border-emerald-200 bg-emerald-50/80 text-forest"
              : "border-red-200 bg-red-50 text-red-700"
          }`}
        >
          <div className="flex items-center gap-2 font-semibold">
            {remainingSeconds > 0 ? <Lock className="h-4 w-4 shrink-0" /> : <Clock className="h-4 w-4 shrink-0" />}
            <span>
              {remainingSeconds > 0
                ? `10m location frozen for you · Upload After Activity within 30 mins`
                : "30-minute After-photo validity window expired! Retake Before Activity to restart."}
            </span>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-1 font-mono font-bold border border-current/20">
            <Clock className="h-3.5 w-3.5" />
            {formatCountdown(remainingSeconds)}
          </span>
        </div>
      )}

      {accuracyWarning && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-800">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{accuracyWarning}</span>
        </div>
      )}

      {activeSlot && (
        <div className="rounded-2xl border-2 border-forest bg-ink overflow-hidden shadow-soft">
          <div className="flex items-center justify-between bg-forest text-white px-4 py-2.5 text-xs font-semibold">
            <span>
              Live GPS Camera — Capturing{" "}
              {activeSlot === "before" ? "Photo 1: Before Activity" : "Photo 2: After Activity"}
            </span>
            <button
              type="button"
              onClick={stopStream}
              className="rounded-lg p-1 hover:bg-white/15"
              aria-label="Close camera"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <video ref={videoRef} autoPlay playsInline muted className="w-full max-h-80 object-cover" />
          <div className="flex items-center justify-between gap-3 bg-white p-4 border-t border-sage-border">
            <button type="button" onClick={stopStream} className="eco-btn-secondary text-xs">
              Cancel
            </button>
            <button
              type="button"
              disabled={capturingGps}
              onClick={capturePhotoWithGps}
              className="eco-btn-primary text-xs"
            >
              <Camera className="h-4 w-4" />
              {capturingGps ? "Recording Photo & GPS..." : "Capture Photo + GPS"}
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <CaptureCard
          title="Before Activity"
          stepBadge="Photo 1"
          capture={beforeCapture}
          collegeLocation={collegeLocation}
          onOpenCamera={() => startCameraFor("before")}
          onRetake={async () => {
            if (onRetakeBefore) {
              await onRetakeBefore();
            } else {
              if (beforeCapture?.previewUrl) URL.revokeObjectURL(beforeCapture.previewUrl);
              onCaptureBefore(null);
            }
            startCameraFor("before");
          }}
          testModeEnabled={testModeEnabled}
          onSelectTestFile={(f) => handleTestFileUpload("before", f)}
          lockSummary={
            beforeCapture && activeLock && remainingSeconds > 0
              ? `10m Spot Reserved (${formatCountdown(remainingSeconds)} left)`
              : ""
          }
          disabled={disabled || lockingSpot || Boolean(activeSlot) || loadingSlot === "before"}
        />
        <CaptureCard
          title="After Activity"
          stepBadge="Photo 2"
          capture={afterCapture}
          collegeLocation={collegeLocation}
          onOpenCamera={() => startCameraFor("after")}
          onRetake={() => {
            if (afterCapture?.previewUrl) URL.revokeObjectURL(afterCapture.previewUrl);
            onCaptureAfter(null);
            startCameraFor("after");
          }}
          testModeEnabled={testModeEnabled}
          onSelectTestFile={(f) => handleTestFileUpload("after", f)}
          lockedMessage={
            !beforeCapture || !activeLock
              ? "Capture Before photo first"
              : remainingSeconds <= 0
              ? "30-min window expired · Retake Before"
              : ""
          }
          disabled={disabled || lockingSpot || Boolean(activeSlot) || loadingSlot === "after"}
        />
      </div>
    </div>
  );
}
