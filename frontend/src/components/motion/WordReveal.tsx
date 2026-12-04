import { motion, useReducedMotion } from "framer-motion";
import { EXPO_OUT } from "@/lib/cinematic";

interface WordRevealProps {
  text: string;
  className?: string;
  delay?: number;
  stagger?: number;
  as?: "h1" | "h2" | "h3" | "p" | "span";
}

/**
 * Per-word masked rise — each word sits in an overflow-hidden wrapper
 * and slides up from y:110%. Descender-safe padding prevents glyph clipping.
 */
export default function WordReveal({
  text,
  className = "",
  delay = 0,
  stagger = 0.045,
  as: Tag = "span",
}: WordRevealProps) {
  const reduce = useReducedMotion();
  const words = text.split(" ");

  return (
    <Tag className={className}>
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">
        {words.map((word, i) => (
          <span
            key={`${word}-${i}`}
            className="inline-block overflow-hidden align-bottom"
            style={{ paddingBottom: "0.14em", marginBottom: "-0.14em" }}
          >
            <motion.span
              className="block"
              initial={{ y: reduce ? 0 : "110%" }}
              whileInView={{ y: 0 }}
              viewport={{ once: true, margin: "-60px" }}
              transition={{ delay: delay + i * stagger, duration: 0.8, ease: EXPO_OUT }}
            >
              {word}
              {i < words.length - 1 ? "\u00A0" : ""}
            </motion.span>
          </span>
        ))}
      </span>
    </Tag>
  );
}
