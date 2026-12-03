import { motion, useReducedMotion } from "framer-motion";

export function ArabicWordReveal({ text, className = "", immediate = false }: {
  text: string; className?: string; immediate?: boolean;
}) {
  const reducedMotion = useReducedMotion();
  const words = text.split(/(\s+)/u);
  let wordIndex = 0;

  return (
    <span aria-label={text} className={`inline ${className}`}>
      {words.map((part, index) => {
        if (/^\s+$/u.test(part)) return <span key={`space-${index}`}>{part}</span>;
        const order = wordIndex++;
        return (
          <span key={`${part}-${index}`} className="inline-block overflow-hidden align-bottom pb-[0.12em]">
            <motion.span
              className="inline-block"
              initial={immediate || reducedMotion ? false : { y: "108%", opacity: 0 }}
              animate={{ y: "0%", opacity: 1 }}
              transition={{ duration: 0.65, delay: reducedMotion ? 0 : 0.2 + order * 0.075, ease: [0.22, 1, 0.36, 1] }}
            >
              {part}
            </motion.span>
          </span>
        );
      })}
    </span>
  );
}
