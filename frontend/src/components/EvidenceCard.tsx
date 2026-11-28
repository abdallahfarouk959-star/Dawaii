import { ExternalLink } from "lucide-react";
import type { Evidence } from "../types/api.ts";

interface EvidenceCardProps {
  evidence: Evidence;
  expanded?: boolean;
}

export function EvidenceCard({ evidence, expanded = false }: EvidenceCardProps) {
  return (
    <div className="rounded-xl border border-sage/50 bg-base p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-forest/85">
        <span className="font-bold text-forest/95">{evidence.label}</span>
        <span className="font-english" dir="ltr">
          {evidence.source_id}
        </span>
      </div>

      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-forest/80">
        {evidence.source_version !== null && (
          <span className="font-english" dir="ltr">
            Version · {evidence.source_version}
          </span>
        )}
        {evidence.source_updated_at !== null && (
          <span className="font-english" dir="ltr">
            Updated · {evidence.source_updated_at.slice(0, 10)}
          </span>
        )}
        <span className="font-english" dir="ltr">
          Retrieved · {evidence.retrieved_at.slice(0, 10)}
        </span>
      </div>

      {expanded && (
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-forest/80">
          {evidence.source_record_id !== null && (
            <span className="font-english" dir="ltr">
              Record · {evidence.source_record_id}
            </span>
          )}
          {evidence.license !== null && (
            <span className="font-english" dir="ltr">
              License · {evidence.license}
            </span>
          )}
        </div>
      )}

      {evidence.url !== null && (
        <a
          href={evidence.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-3 inline-flex items-center gap-1.5 text-xs text-forest/90 transition-colors hover:text-forest"
          dir="ltr"
        >
          <ExternalLink className="h-3 w-3" aria-hidden="true" />
          عرض المصدر
        </a>
      )}
    </div>
  );
}
