import { useId } from "react";
import "./Choice.css";

// A labelled row of buttons, one of them pressed. options: [{ id, name }]. `pair` puts two in a row on the side panel.
export default function Choice({ label, options, chosen, onChoose, pair }) {
  const id = useId();
  return (
    <div className={pair ? "choice pair" : "choice"}>
      <p id={id}>{label}</p>
      <div role="group" aria-labelledby={id}>
        {options.map((o) => (
          <button key={o.id} type="button" aria-pressed={o.id === chosen} onClick={() => onChoose(o.id)}>
            {o.name}
          </button>
        ))}
      </div>
    </div>
  );
}
