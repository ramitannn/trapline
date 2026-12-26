import { useLayoutEffect, useRef } from "react";

const PAD = 90;

// A room's number on top of the map. Clicking it is the same as clicking the room; the room itself
// carries the label for screen readers and the keyboard.
export default function Plate({ name, n, weak, total, at: [x, y], picked, focused, onPick }) {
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
  }, [name, n, total, x, y]);

  const state = [weak && "weak", picked && "picked", focused && "focus"].filter(Boolean).join(" ");
  return (
    <g className={`plate ${state}`} aria-hidden="true" onClick={() => onPick(name)}>
      <rect ref={box} rx="70" />
      {weak ? (
        <text ref={text} x={x} y={y} dy=".35em">
          <tspan className="plate-name">{name} </tspan>
          {n}
        </text>
      ) : (
        <text ref={text} x={x} y={y}>
          <tspan x={x}>{name}</tspan>
          <tspan x={x} dy="1.1em">
            {n} of {total}
          </tspan>
        </text>
      )}
    </g>
  );
}
