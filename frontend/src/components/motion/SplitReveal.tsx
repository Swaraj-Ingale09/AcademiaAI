import { motion, useReducedMotion } from "framer-motion";

interface SplitRevealProps {
  /** Plain text only — no nested markup. */
  text: string;
  className?: string;
  delay?: number;
  stagger?: number;
  /** Words (punctuation-insensitive) rendered in the accent color. */
  accentWords?: string[];
  /** Word offset per line-ish group; default fires once on enter. */
  once?: boolean;
}

/**
 * Masked word-by-word kinetic reveal: each word rises out of an overflow
 * mask with a soft blur, staggered like film titles. One system for every
 * section heading on the site.
 */
export default function SplitReveal({ text, className = "", delay = 0, stagger = 0.055, accentWords, once = true }: SplitRevealProps) {
  const reduce = useReducedMotion();
  const words = text.split(" ");
  const isAccent = (w: string) => !!accentWords?.map((a) => a.toLowerCase()).includes(w.replace(/[^\w]/g, "").toLowerCase());

  if (reduce) return <span className={className}>{text}</span>;

  return (
    <span className={className} aria-label={text}>
      {words.map((word, i) => (
        <span
          key={`${word}-${i}`}
          aria-hidden="true"
          className="inline-block overflow-hidden align-bottom"
          style={{ paddingBottom: "0.12em", marginBottom: "-0.12em" }}
        >
          <motion.span
            className={`inline-block will-change-transform ${isAccent(word) ? "text-[var(--c-accent)] italic" : ""}`}
            initial={{ y: "118%", opacity: 0, filter: "blur(7px)" }}
            whileInView={{ y: "0%", opacity: 1, filter: "blur(0px)" }}
            viewport={{ once, margin: "-56px" }}
            transition={{
              duration: 0.9,
              delay: delay + i * stagger,
              ease: [0.19, 1, 0.22, 1],
            }}
          >
            {word}
            {i < words.length - 1 ? "\u00A0" : ""}
          </motion.span>
        </span>
      ))}
    </span>
  );
}
