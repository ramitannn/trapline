import { useId, useState } from "react";
import "./Choice.css";
import "./Menu.css";

// The same question as Choice, folded into a menu, for the ones a coach changes less often.
// Focus stays on the button; `active` is the option the arrow keys are on, or null when the menu is closed.
export default function Menu({ label, options, chosen, onChoose }) {
  const id = useId();
  const [active, setActive] = useState(null);
  const open = active !== null;
  const at = Math.max(0, options.findIndex((o) => o.id === chosen));
  const last = options.length - 1;

  const choose = (i) => {
    setActive(null);
    if (options[i].id !== chosen) onChoose(options[i].id);
  };
  const onKeyDown = (e) => {
    const move = { ArrowDown: Math.min(last, active + 1), ArrowUp: Math.max(0, active - 1), Home: 0, End: last }[e.key];
    const press = e.key === "Enter" || e.key === " ";
    if (open && e.key === "Escape") setActive(null);
    else if (open && press) choose(active);
    else if (press || move !== undefined) setActive(open ? move : at);
    else return;
    e.preventDefault();
  };

  return (
    <div className="choice menu">
      <p id={`${id}label`}>{label}</p>
      <button
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={`${id}list`}
        aria-labelledby={`${id}label`}
        aria-activedescendant={open ? `${id}${active}` : undefined}
        onClick={(e) => {
          e.currentTarget.focus(); // Safari does not focus a clicked button, and losing focus is what closes the menu
          setActive(open ? null : at);
        }}
        onBlur={() => setActive(null)}
        onKeyDown={onKeyDown}
      >
        <span>
          {options[at].name} {options[at].detail && <small>{options[at].detail}</small>}
        </span>
      </button>
      <ul id={`${id}list`} role="listbox" aria-labelledby={`${id}label`} hidden={!open}>
        {options.map((o, i) => (
          <li
            key={o.id}
            id={`${id}${i}`}
            role="option"
            aria-selected={i === at}
            className={i === active ? "active" : undefined}
            ref={i === active ? (node) => node?.scrollIntoView({ block: "nearest" }) : undefined}
            onMouseEnter={() => setActive(i)}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => choose(i)}
          >
            {o.name} {o.detail && <small>{o.detail}</small>}
          </li>
        ))}
      </ul>
    </div>
  );
}
