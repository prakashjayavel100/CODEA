import { useEffect, useState } from "react";
import { resolveAssetUrl } from "../../services/api";

export default function SubmissionPhoto({ src, alt, className = "" }) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const resolved = resolveAssetUrl(src);

  useEffect(() => {
    setFailed(false);
    setLoaded(false);
  }, [src]);

  if (!resolved || failed) {
    return (
      <div
        className={`${className} flex items-center justify-center bg-cream text-[10px] font-medium text-sage-muted text-center p-1`}
        title="Original photo unavailable"
      >
        N/A
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden ${className}`}>
      {!loaded && (
        <div className="absolute inset-0 bg-sage/50 animate-pulse flex items-center justify-center text-[10px] text-sage-muted">
          Loading...
        </div>
      )}
      <img
        src={resolved}
        alt={alt}
        onLoad={() => setLoaded(true)}
        onError={() => {
          setLoaded(true);
          setFailed(true);
        }}
        className={`h-full w-full object-cover ${loaded ? "opacity-100" : "opacity-0"}`}
      />
    </div>
  );
}
