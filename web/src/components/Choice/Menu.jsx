import { useId, useRef, useState } from "react";
import { matching } from "../../lib/search.js";
import "./Choice.css";
import "./Menu.css";

// The same question as Choice, folded into a menu, for the ones a coach changes less often. `search` names what a long list holds and adds a box to find it.
// Focus stays on the button, or in the search box while that is open; `active` is the option the arrow keys are on, or null when the menu is closed.
export default function Menu({ label, options, chosen, onChoose, search }) {
  const id = useId();
  const button = useRef(null);
  const [active, setActive] = useState(null);
  const [typed, setTyped] = useState("");
  const open = active !== null;
  const now = options.find((o) => o.id === chosen) || options[0];
  const shown = search ? matching(options, typed) : options;
  const last = shown.length - 1;

  const show = () => {
    setTyped("");
    setActive(options.indexOf(now));
  };
  const choose = (i) => {
    if (!shown[i]) return;
    setActive(null);
    button.current.focus();
    if (shown[i].id !== chosen) onChoose(shown[i].id);
  };
  const onKeyDown = (e) => {
    if (e.nativeEvent.isComposing) return;
    const typing = e.target !== button.current; // these keys belong to the text there
    const move = { ArrowDown: Math.min(last, active + 1), ArrowUp: Math.max(0, active - 1), ...(!typing && { Home: 0, End: last }) }[e.key];
    const press = e.key === "Enter" || (e.key === " " && !typing);
    if (open && e.key === "Escape") {
      setActive(null);
      button.current.focus();
    } else if (open && press) choose(active);
    else if (press || move !== undefined) open ? setActive(move) : show();
    else return;
    e.preventDefault();
  };
  const combobox = { role: "combobox", "aria-haspopup": "listbox", "aria-expanded": open, "aria-controls": `${id}list`, "aria-activedescendant": open && shown.length ? `${id}${active}` : undefined };

  return (
    <div className="choice menu" onBlur={(e) => e.currentTarget.contains(e.relatedTarget) || setActive(null)} onKeyDown={onKeyDown}>
      <p id={`${id}label`}>{label}</p>
      <button
        ref={button}
        type="button"
        {...(search ? { "aria-haspopup": "listbox", "aria-expanded": open, "aria-labelledby": `${id}label ${id}now` } : { ...combobox, "aria-labelledby": `${id}label` })}
        onMouseDown={(e) => open && e.preventDefault()} // else leaving the search box closes the menu and the click opens it again
        onClick={(e) => {
          e.currentTarget.focus(); // Safari does not focus a clicked button, and losing focus is what closes the menu
          open ? setActive(null) : show();
        }}
      >
        <span id={`${id}now`}>
          {now.name} {now.detail && <small>{now.detail}</small>}
        </span>
      </button>
      <div className="pop" hidden={!open}>
        {search && open && (
          <input
            type="text"
            autoFocus
            autoComplete="off"
            spellCheck="false"
            {...combobox}
            aria-autocomplete="list"
            aria-label={search}
            placeholder={search}
            value={typed}
            onChange={(e) => {
              setTyped(e.target.value);
              setActive(0);
            }}
          />
        )}
        <ul id={`${id}list`} role="listbox" aria-labelledby={`${id}label`}>
          {shown.map((o, i) => (
            <li
              key={o.id}
              id={`${id}${i}`}
              role="option"
              aria-selected={o === now}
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
        {search && <p role="status">{open && !shown.length && "No match. Check the spelling."}</p>}
      </div>
    </div>
  );
}
