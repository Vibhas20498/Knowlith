import { useEffect, useState } from "react";

export default function AnimatedNumber({ value }) {
  const target = Number.isFinite(value) ? value : 0;
  const [displayValue, setDisplayValue] = useState(target);

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    if (prefersReduced) {
      setDisplayValue(target);
      return undefined;
    }

    const startValue = displayValue;
    const diff = target - startValue;
    if (diff === 0) return undefined;

    const duration = 360;
    const startTime = performance.now();
    let frameId = null;

    const tick = (now) => {
      const progress = Math.min(1, (now - startTime) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayValue(Math.round(startValue + diff * eased));
      if (progress < 1) {
        frameId = requestAnimationFrame(tick);
      }
    };

    frameId = requestAnimationFrame(tick);
    return () => {
      if (frameId !== null) {
        cancelAnimationFrame(frameId);
      }
    };
    // Intentionally animate from current displayed value whenever target changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target]);

  return <span className="font-mono tabular-nums">{displayValue.toLocaleString()}</span>;
}
