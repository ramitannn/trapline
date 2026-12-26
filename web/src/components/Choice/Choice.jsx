import { useId } from "react";
import "./Choice.css";

// The one control on the page: a labelled row of buttons, one of them pressed.
// options: [{ id, name, detail }]
export default function Choice({ label, options, chosen, onChoose }) {
  const id = useId();
  return (
    <div className="choice">
      <p id={id}>{label}</p>
      <div role="group" aria-labelledby={id}>
        {options.map((o) => (
          <button key={o.id} type="button" aria-pressed={o.id === chosen} onClick={() => onChoose(o.id)}>
            {o.name}
            {o.detail && <small>{o.detail}</small>}
          </button>
        ))}
      </div>
    </div>
  );
}
