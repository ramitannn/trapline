import { useId } from "react";
import "./Choice.css";

// A labelled row of buttons, one of them pressed. options: [{ id, name, off }], where `off` cannot be pressed.
export default function Choice({ label, options, chosen, onChoose }) {
  const id = useId();
  return (
    <div className="choice">
      <p id={id}>{label}</p>
      <div role="group" aria-labelledby={id}>
        {options.map((o) => (
          <button key={o.id} type="button" aria-pressed={o.id === chosen} disabled={o.off} onClick={() => onChoose(o.id)}>
            {o.name}
          </button>
        ))}
      </div>
    </div>
  );
}
