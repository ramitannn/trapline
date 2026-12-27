import { useLayoutEffect, useRef } from "react";

const PAD = 90;

// A room's number on top of the map. Clicking it is the same as clicking the room; the room itself
// carries the label for screen readers and the keyboard.
export default function Plate({ name, n, weak, total, picked, focused, onPick, textLines, interactive = true }) {
  const text = useRef(null);
  const box = useRef(null);

  // The box is sized from the drawn text, and again when the text size changes on a phone.
  useLayoutEffect(() => {
    const fit = () => {
      const t = text.current.getBBox();
      const size = { x: t.x - PAD, y: t.y - PAD / 2, width: t.width + 2 * PAD, height: t.height + PAD };
      for (const [key, value] of Object.entries(size)) box.current.setAttribute(key, value);
    };
    fit();
    const phone = matchMedia("(max-width: 600px)");
    phone.addEventListener("change", fit);
    return () => phone.removeEventListener("change", fit);
  }, [name, n, total, textLines?.join()]);

  const state = [weak && "weak", picked && "picked", focused && "focus", !interactive && "static", textLines && "lines"].filter(Boolean).join(" ");
  return (
    <g className={`plate ${state}`} aria-hidden="true" onClick={interactive ? () => onPick(name) : undefined}>
      <rect ref={box} rx="70" />
      {textLines ? (
        <text ref={text}>
          {textLines.map((line, i) => <tspan key={line} x="0" dy={i ? "1.1em" : `${0.35 - 0.55 * (textLines.length - 1)}em`}>{line}</tspan>)}
        </text>
      ) : weak ? (
        <text ref={text} dy=".35em">
          <tspan className="plate-name">{name} </tspan>
          {n}
        </text>
      ) : (
        <text ref={text}>
          <tspan x="0">{name}</tspan>
          <tspan x="0" dy="1.1em">
            {n} of {total}
          </tspan>
        </text>
      )}
    </g>
  );
}
