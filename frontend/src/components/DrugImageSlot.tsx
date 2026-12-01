import { useEffect, useState } from "react";
import { Pill } from "lucide-react";

interface DrugImageSlotProps {
  imageUrl?: string | null;
  alt: string;
  size?: "compact" | "showcase";
  className?: string;
}

export function DrugImageSlot({
  imageUrl,
  alt,
  size = "compact",
  className = "",
}: DrugImageSlotProps) {
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    setHasError(false);
  }, [imageUrl]);

  const trimmedUrl = typeof imageUrl === "string" ? imageUrl.trim() : "";
  const showImage = trimmedUrl.length > 0 && !hasError;

  const sizeClasses =
    size === "showcase"
      ? "h-28 w-28 sm:h-36 sm:w-36 shrink-0 rounded-xl"
      : "h-20 w-20 shrink-0 rounded-xl";

  return (
    <div
      className={`flex items-center justify-center overflow-hidden border border-sage/50 bg-base/70 ${sizeClasses} ${className}`}
    >
      {showImage ? (
        <img
          src={trimmedUrl}
          alt={alt}
          loading="lazy"
          decoding="async"
          onError={() => setHasError(true)}
          className="h-full w-full object-contain p-1.5"
        />
      ) : (
        <div className="flex flex-col items-center justify-center gap-1.5 px-2 text-center text-forest/70">
          <Pill
            className={size === "showcase" ? "h-8 w-8" : "h-6 w-6"}
            aria-hidden="true"
          />
          {size === "showcase" && (
            <span className="text-[0.68rem] leading-tight">صورة الدواء</span>
          )}
        </div>
      )}
    </div>
  );
}

