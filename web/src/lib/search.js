// Search without caring for capitals or accents, so "kru" finds "KRÜ".
const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

// The options whose name, or `also` (a player's team), holds what was typed.
export const matching = (options, typed) => options.filter((o) => plain(`${o.name} ${o.also || ""}`).includes(plain(typed)));
