// Links between the screens, plus the demo warning and sample data.
(async () => {
  const pages = [["/", "Patient"], ["/staff", "Front desk"], ["/doctor", "Doctor"], ["/management", "Management"]];
  const nav = document.createElement("nav");
  nav.style.cssText = "display:flex;gap:1rem;flex-wrap:wrap;border-bottom:1px solid #ccd6dc;padding-bottom:.5rem";
  for (const [href, text] of pages) {
    const link = document.createElement("a");
    link.href = href;
    link.textContent = text;
    link.style.color = "#0b6e69";
    if (location.pathname === href) link.style.fontWeight = "700";
    nav.append(link);
  }
  document.body.prepend(nav);
  const {demo} = await (await fetch("/api/config")).json();
  if (!demo) return;
  const note = document.createElement("p");
  note.style.cssText = "background:#fff1dc;padding:.5rem .7rem;border-radius:6px";
  note.textContent = "Public demo, not medical advice. Do not enter real names or health details. Only your browser sees what you enter, for up to an hour. ";
  const add = document.createElement("button");
  add.textContent = "Add made-up patients";
  add.onclick = async () => { await fetch("/api/demo/patients", {method: "POST"}); location.reload(); };
  note.append(add);
  nav.after(note);
  // A shared link ending in ?sample=1 opens with patients already there.
  if (new URLSearchParams(location.search).has("sample")) {
    await fetch("/api/demo/patients", {method: "POST"});
    if (typeof load === "function") load();
  }
})();
