import { useEffect, useRef, useState } from "react";
import { Maximize2, X } from "lucide-react";
import { resolveAssetUrl } from "../../services/api";

export default function SubmissionPhoto({
  src,
  alt,
  className = "",
  fit = "cover",
  zoomable = false,
}) {
  const resolved = resolveAssetUrl(src);
  const [loadedUrl, setLoadedUrl] = useState("");
  const [failedUrl, setFailedUrl] = useState("");
  const [zoomOpen, setZoomOpen] = useState(false);
  const imgRef = useRef(null);

  const isFailed = !resolved || failedUrl === resolved;
  const isLoaded = Boolean(resolved) && loadedUrl === resolved;

  useEffect(() => {
    const img = imgRef.current;
    if (resolved && img && img.complete) {
      if (img.naturalWidth > 0) {
        setLoadedUrl(resolved);
      } else {
        setFailedUrl(resolved);
      }
    }
  }, [resolved]);

  if (isFailed) {
    return (
      <div
        className={`${className} flex items-center justify-center bg-cream text-[10px] font-medium text-sage-muted text-center p-1`}
        title="Original photo unavailable"
      >
        N/A
      </div>
    );
  }

  const fitClass = fit === "contain" ? "object-contain" : "object-cover";

  return (
    <>
      <div
        className={`relative overflow-hidden ${zoomable ? "group cursor-zoom-in" : ""} ${className}`}
        onClick={() => {
          if (zoomable) setZoomOpen(true);
        }}
      >
        {!isLoaded && (
          <div className="pointer-events-none absolute inset-0 bg-sage/40 animate-pulse flex items-center justify-center text-[10px] text-sage-muted">
            Loading...
          </div>
        )}
        <img
          ref={imgRef}
          src={resolved}
          alt={alt}
          onLoad={() => setLoadedUrl(resolved)}
          onError={() => setFailedUrl(resolved)}
          className={`relative z-10 h-full w-full ${fitClass}`}
        />
        {zoomable && (
          <span className="pointer-events-none absolute bottom-2 right-2 z-20 inline-flex items-center gap-1 rounded-lg bg-ink/75 px-2 py-1 text-[10px] font-semibold text-white opacity-90 group-hover:opacity-100">
            <Maximize2 className="h-3 w-3" />
            Full View
          </span>
        )}
      </div>

      {zoomOpen && (
        <div
          className="fixed inset-0 z-[80] flex items-center justify-center bg-ink/85 p-4 backdrop-blur-[2px]"
          onClick={() => setZoomOpen(false)}
        >
          <button
            type="button"
            onClick={() => setZoomOpen(false)}
            className="absolute top-4 right-4 rounded-full bg-white/15 p-2 text-white hover:bg-white/25"
            aria-label="Close full image view"
          >
            <X className="h-6 w-6" />
          </button>
          <img
            src={resolved}
            alt={alt}
            onClick={(e) => e.stopPropagation()}
            className="max-h-[90vh] max-w-[95vw] rounded-xl object-contain shadow-soft bg-black"
          />
        </div>
      )}
    </>
  );
}
