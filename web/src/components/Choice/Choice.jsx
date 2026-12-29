import { useId } from "react";
import Icon from "../Icon/Icon.jsx";
import "./Choice.css";

// A labelled row of buttons, one of them pressed. options: [{ id, name }]. `icons` puts a drawing before each name.
export default function Choice({ label, options, chosen, onChoose, icons }) {
  const id = useId();
  return (
    <div className={icons ? "choice with-icons" : "choice"}>
      <p id={id}>
        {icons && <Icon name={label} />}
        {label}
      </p>
      <div role="group" aria-labelledby={id}>
        {options.map((o) => (
          <button key={o.id} type="button" aria-pressed={o.id === chosen} onClick={() => onChoose(o.id)}>
            {icons && <Icon name={o.id} />}
            {o.name}
          </button>
        ))}
      </div>
    </div>
  );
}
