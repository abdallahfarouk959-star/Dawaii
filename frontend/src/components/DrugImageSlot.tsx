import { useEffect, useState } from "react";
import { Pill, ZoomIn } from "lucide-react";
import { DrugImageLightbox } from "./DrugImageLightbox.tsx";

interface DrugImageSlotProps {
  imageUrl?: string | null;
  alt: string;
  priceEgp?: number | null;
  barcode?: string | null;
  size?: "compact" | "showcase";
  className?: string;
}

export function DrugImageSlot({
  imageUrl,
  alt,
  priceEgp,
  barcode,
  size = "compact",
  className = "",
}: DrugImageSlotProps) {
  const [hasError, setHasError] = useState(false);
  const [isZoomed, setIsZoomed] = useState(false);

  useEffect(() => {
    setHasError(false);
    setIsZoomed(false);
  }, [imageUrl]);

  const trimmedUrl = typeof imageUrl === "string" ? imageUrl.trim() : "";
  const showImage = trimmedUrl.length > 0 && !hasError;

  const sizeClasses =
    size === "showcase"
      ? "h-28 w-28 sm:h-36 sm:w-36 shrink-0 rounded-xl"
      : "h-20 w-20 shrink-0 rounded-xl";
  const slotClasses = `flex items-center justify-center overflow-hidden border border-sage/50 bg-base/70 ${sizeClasses} ${className}`;

  return (
    <>
      {showImage ? (
        <button
          type="button"
          aria-label={`تكبير صورة ${alt}`}
          aria-haspopup="dialog"
          aria-expanded={isZoomed}
          onClick={(event) => {
            event.stopPropagation();
            event.currentTarget.focus({ preventScroll: true });
            setIsZoomed(true);
          }}
          className={`${slotClasses} relative cursor-zoom-in p-0 transition-colors hover:border-pine focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pine`}
        >
          <img
            src={trimmedUrl}
            alt={alt}
            loading="lazy"
            decoding="async"
            onError={() => {
              setHasError(true);
              setIsZoomed(false);
            }}
            className="h-full w-full object-contain p-1.5"
          />
          <span className="pointer-events-none absolute bottom-1 left-1 flex h-6 w-6 items-center justify-center rounded-md bg-pine text-[color:theme(colors.base)]" aria-hidden="true">
            <ZoomIn className="h-4 w-4" />
          </span>
        </button>
      ) : (
        <div className={slotClasses}>
          <div className="flex flex-col items-center justify-center gap-1.5 px-2 text-center text-forest/70">
            <Pill
              className={size === "showcase" ? "h-8 w-8" : "h-6 w-6"}
              aria-hidden="true"
            />
            {size === "showcase" && (
              <span className="text-[0.68rem] leading-tight">صورة الدواء</span>
            )}
          </div>
        </div>
      )}
      {isZoomed && showImage && (
        <DrugImageLightbox
          imageUrl={trimmedUrl}
          name={alt}
          priceEgp={priceEgp}
          barcode={barcode}
          onClose={() => setIsZoomed(false)}
        />
      )}
    </>
  );
}

