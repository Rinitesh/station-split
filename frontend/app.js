/* Station Split web app. Plain JavaScript, no build step, no third-party code. */
(() => {
  "use strict";

  const CFG = window.SS_CONFIG || {};
  const API = (CFG.apiUrl || "").replace(/\/$/, "");
  const MIN = 60000, DAY = 86400000, IST_OFF = 330 * MIN;
  const POLL_MS = 3000;

  const $ = (sel, root = document) => root.querySelector(sel);
  const app = $("#app");

  const S = {
    meta: null,
    view: null,
    page: "ride",
    station: localStorage.getItem("ss.station") || "",
    chatSig: "",
    auth: { mode: "signin", email: "", password: "" },
    shape: "",
    busy: false,
  };

  // ------------------------------------------------------------------ icons
  const ICONS = {
    train: '<rect x="5" y="3" width="14" height="13" rx="3"/><path d="M5 10h14M8.5 13h.01M15.5 13h.01M7 16l-1 4M17 16l1 4"/>',
    pin: '<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    check: '<path d="m5 12 5 5 9-10"/>',
    fog: '<path d="M4 10h12a3 3 0 1 0-3-3"/><path d="M3 14h18M6 18h12"/>',
    forward: '<path d="m13 6 6 6-6 6M5 6l6 6-6 6"/>',
    reset: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
    leave: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3"/>',
    share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',
    block: '<circle cx="12" cy="12" r="9"/><path d="m5.7 5.7 12.6 12.6"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    car: '<path d="M5 17h14v-5l-2-5H7l-2 5z"/><circle cx="8" cy="17" r="2"/><circle cx="16" cy="17" r="2"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/>',
    chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
    send: '<path d="M4 12 20 4l-6 16-3-7z"/>',
    userCheck: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 11l2 2 4-4"/>',
  };
  const icon = (n, cls = "") =>
    `<svg class="icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[n]}</svg>`;

  // ------------------------------------------------------------------ formatting
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const timeFmt = new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit", hour12: true });
  const t = (ms) => timeFmt.format(new Date(ms)).toUpperCase();
  const hhmm = (ms) => new Date(ms + IST_OFF).toISOString().slice(11, 16);
  const rupees = (n) => "₹" + Number(n).toLocaleString("en-IN");
  const zoneName = (z) => S.meta?.zones?.[z]?.name || z;
  const PLURALS = { person: "people" };
  const plural = (n, word) => `${n} ${n === 1 ? word : (PLURALS[word] || word + "s")}`;
  const initials = (name) => esc((name || "?").trim().charAt(0).toUpperCase());

  /** "02:15" -> epoch ms: the occurrence closest to the station clock. */
  function parseTime(value, nowMs) {
    const [h, m] = String(value).split(":").map(Number);
    if (!Number.isFinite(h) || !Number.isFinite(m)) throw new Error("Enter a valid time.");
    const dayStart = Math.floor((nowMs + IST_OFF) / DAY) * DAY - IST_OFF;
    let ms = dayStart + h * 3600000 + m * MIN;
    if (ms < nowMs - 6 * 3600000) ms += DAY;
    if (ms > nowMs + 18 * 3600000) ms -= DAY;
    return ms;
  }

  function badges(p) {
    let out = "";
    if (p.badge === "student") out += `<span class="badge badge-student">${icon("shield", "sm")}College email</span>`;
    else if (p.badge === "work") out += `<span class="badge badge-work">${icon("shield", "sm")}Work email</span>`;
    else out += `<span class="badge">Personal email</span>`;
    if (p.isWoman) out += `<span class="badge badge-woman">Woman</span>`;
    if (p.womenOnly) out += `<span class="badge badge-woman">Women-only</span>`;
    if (p.trust === "official") out += `<span class="badge badge-student">Official emails only</span>`;
    return out;
  }

  let toastTimer;
  function toast(msg, kind = "") {
    const el = $("#toast");
    el.textContent = msg;
    el.className = "toast " + kind;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, kind === "error" ? 6000 : 3500);
  }

  // ------------------------------------------------------------------ auth (Amazon Cognito user pool API)
  const tokens = {
    get() { try { return JSON.parse(localStorage.getItem("ss.tokens")) || null; } catch { return null; } },
    set(v) { v ? localStorage.setItem("ss.tokens", JSON.stringify(v)) : localStorage.removeItem("ss.tokens"); },
  };

  async function cognito(target, body) {
    const res = await fetch(`https://cognito-idp.${CFG.region}.amazonaws.com/`, {
      method: "POST",
      headers: { "Content-Type": "application/x-amz-json-1.1", "X-Amz-Target": "AWSCognitoIdentityProviderService." + target },
      body: JSON.stringify({ ClientId: CFG.clientId, ...body }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(friendlyAuthError(data));
    return data;
  }

  function friendlyAuthError(d) {
    const type = (d.__type || "").split("#").pop();
    return ({
      NotAuthorizedException: "Incorrect email or password.",
      UserNotFoundException: "Incorrect email or password.",
      UsernameExistsException: "An account with this email already exists. Sign in instead.",
      CodeMismatchException: "That code isn't right. Check the email and try again.",
      ExpiredCodeException: "That code has expired. Send a new one.",
      InvalidPasswordException: "Password must be at least 8 characters and include a number.",
      LimitExceededException: "Too many attempts. Please wait a few minutes.",
      TooManyRequestsException: "Too many attempts. Please wait a few minutes.",
      UserNotConfirmedException: "Please verify your email first.",
    })[type] || d.message || "Sign-in failed. Please try again.";
  }

  function saveTokens(r, refresh) {
    tokens.set({ access: r.AccessToken, refresh: r.RefreshToken || refresh, exp: Date.now() + (r.ExpiresIn - 120) * 1000 });
  }

  async function signIn(email, password) {
    const r = await cognito("InitiateAuth", { AuthFlow: "USER_PASSWORD_AUTH", AuthParameters: { USERNAME: email, PASSWORD: password } });
    saveTokens(r.AuthenticationResult);
  }

  async function accessToken() {
    const tk = tokens.get();
    if (!tk) return null;
    if (Date.now() < tk.exp) return tk.access;
    try {
      const r = await cognito("InitiateAuth", { AuthFlow: "REFRESH_TOKEN_AUTH", AuthParameters: { REFRESH_TOKEN: tk.refresh } });
      saveTokens(r.AuthenticationResult, tk.refresh);
      return tokens.get().access;
    } catch { tokens.set(null); return null; }
  }

  function signOut() {
    tokens.set(null);
    S.view = null;
    S.auth = { mode: "signin", email: "", password: "" };
    render();
  }

  // ------------------------------------------------------------------ api
  async function api(method, path, body) {
    const token = await accessToken();
    if (!token) { signOut(); throw new Error("Please sign in."); }
    const res = await fetch(API + path, {
      method,
      headers: { "content-type": "application/json", authorization: "Bearer " + token },
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401) { signOut(); throw new Error(data.error || "Please sign in again."); }
    if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
    return data;
  }

  async function refresh() {
    if (!tokens.get() || S.busy || S.page === "home" || !S.station) return;
    const station = S.station;
    try {
      const v = await api("GET", `/state?station=${encodeURIComponent(station)}`);
      if (station !== S.station || S.busy) return; // user switched station or acted meanwhile
      S.view = v;
      update(false);
    } catch (e) { if (S.view === null && tokens.get()) toast(e.message, "error"); }
  }

  async function act(path, body, okMsg) {
    if (S.busy) return false;
    S.busy = true;
    document.body.classList.add("is-busy");
    try {
      S.view = await api("POST", path, body);
      update(true);
      if (okMsg) toast(okMsg);
      return true;
    } catch (e) {
      toast(e.message, "error");
      return false;
    } finally {
      S.busy = false;
      document.body.classList.remove("is-busy");
    }
  }

  // ------------------------------------------------------------------ routing
  function go(page) {
    S.page = tokens.get() ? "ride" : "home";
    S.view = null;
    S.shape = "";
    render();
    refresh();
    window.scrollTo(0, 0);
  }

  function render() {
    const signedIn = !!tokens.get();
    $("#nav-links").hidden = !signedIn;
    $("#nav-user").hidden = !signedIn;
    if (!CFG.clientId) {
      app.innerHTML = `<div class="card card-pad loading">This site isn't configured yet. Run deploy.sh.</div>`;
      return;
    }
    if (!signedIn) { S.page = "home"; renderHome(); return; }
    S.page = "ride";
    S.shape = "";
    const nu = $("#nav-user");
    if (!nu.dataset.ready) nu.innerHTML = `<button class="btn btn-quiet" data-action="signout">Sign out</button>`;
    if (!S.station) { renderPicker(); return; }
    app.innerHTML = `<div class="loading"><span class="spinner" aria-hidden="true"></span> Loading…</div>`;
    update(false);
  }

  function update(changed) {
    const v = S.view;
    if (!v) return;
    const nu = $("#nav-user");
    if (v.user && nu.dataset.ready !== v.user.name) {
      nu.innerHTML = `<span class="who"><span class="avatar">${initials(v.user.name)}</span><span>${esc(v.user.name)}</span></span>
        <button class="btn btn-quiet" data-action="signout">Sign out</button>`;
      nu.dataset.ready = v.user.name;
    }
    renderRide(v, changed);
  }

  // ------------------------------------------------------------------ home / auth
  function renderHome() {
    const nu = $("#nav-user");
    nu.innerHTML = ""; delete nu.dataset.ready;
    app.innerHTML = `
      <section class="hero">
        <div class="hero-intro">
          <span class="eyebrow">${icon("fog", "sm")} Built for foggy winter nights</span>
          <h1>Nobody should leave a late train alone at 2 AM.</h1>
          <p class="lead">When fog delays trains into the night, Station Split groups passengers arriving at the same station around the same time and heading the same way, so they can share one cab home. When a train slips again or someone drops out, groups re-form automatically.</p>
          <div class="hero-stats" id="hero-stats"></div>
        </div>
        <div class="card auth-card" id="auth"></div>
        <div class="features">
            <div class="feature"><div class="feature-icon">${icon("users")}</div><div><strong>Matched by arrival time and destination</strong><p>Groups of 2–4 people arriving within 30 minutes of each other, going to areas within 8 km.</p></div></div>
            <div class="feature"><div class="feature-icon">${icon("fog")}</div><div><strong>Re-forms as trains slip</strong><p>A later train or a dropout moves only the people affected. Nobody is left alone.</p></div></div>
            <div class="feature"><div class="feature-icon">${icon("shield")}</div><div><strong>Built for safety</strong><p>Verified emails, your approval for anyone without an official email, women-only groups, group chat, blocking and trip sharing with family.</p></div></div>
        </div>
      </section>
      <section class="steps">
        ${[["Tell us your train", "Station, train number, expected arrival and where you're going."],
           ["Get matched", "We group you with people arriving around the same time and going nearby."],
           ["Meet your co-riders", "See who's in your group and chat to agree where to meet. 15 minutes before the first arrival, the group is fixed."],
           ["Share one cab", "Meet at the pickup point. One person books Ola, Uber or a prepaid cab; the rest pay their share by UPI."]]
          .map(([h, p], i) => `<div class="card step-card"><div class="step-num">${i + 1}</div><strong>${h}</strong><p>${p}</p></div>`).join("")}
      </section>`;
    const st = $("#hero-stats");
    if (st) st.innerHTML = [[Object.keys(S.meta.stations).length, "stations"], [Object.keys(S.meta.cities).length, "cities"], [Object.keys(S.meta.zones).length, "drop areas"]]
      .map(([n, l]) => `<div><strong>${n}</strong><span>${l}</span></div>`).join("");
    renderAuth();
  }

  function renderAuth() {
    const box = $("#auth");
    if (!box) return;
    const a = S.auth;
    if (a.mode === "verify") {
      box.innerHTML = `
        <h2>Check your email</h2>
        <p class="sub">We sent a 6-digit code to <strong>${esc(a.email)}</strong>. It can take a minute to arrive; check spam too.</p>
        <form id="f-verify" class="stack" novalidate>
          <div class="field"><label for="code">Verification code</label>
            <input class="input" id="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required></div>
          <div id="auth-err"></div>
          <button class="btn btn-primary btn-block">Verify and continue</button>
        </form>
        <div class="auth-switch"><button class="btn btn-quiet" data-action="resend">Send a new code</button> · <button class="btn btn-quiet" data-action="auth-mode" data-mode="signin">Back to sign in</button></div>`;
      return;
    }
    const up = a.mode === "signup";
    box.innerHTML = `
      <h2>${up ? "Create your account" : "Sign in"}</h2>
      <p class="sub">${up
        ? "Sign up with your college email to get a <strong>College email</strong> badge. Any email works."
        : "Sign in to find people to share a cab with tonight."}</p>
      <form id="f-auth" class="stack" novalidate>
        ${up ? `<div class="field"><label for="name">First name</label><input class="input" id="name" maxlength="24" autocomplete="given-name" required></div>` : ""}
        <div class="field"><label for="email">Email</label><input class="input" id="email" type="email" autocomplete="email" value="${esc(a.email)}" required></div>
        <div class="field"><label for="pw">Password</label><input class="input" id="pw" type="password" autocomplete="${up ? "new-password" : "current-password"}" required>
          ${up ? `<span class="hint">At least 8 characters, including a number.</span>` : ""}</div>
        <div id="auth-err"></div>
        <button class="btn btn-primary btn-block">${up ? "Create account" : "Sign in"}</button>
      </form>
      <div class="auth-switch">${up
        ? `Already have an account? <button class="btn btn-quiet" data-action="auth-mode" data-mode="signin">Sign in</button>`
        : `New to Station Split? <button class="btn btn-quiet" data-action="auth-mode" data-mode="signup">Create an account</button>`}</div>`;
  }

  function authError(msg) {
    const el = $("#auth-err");
    if (el) el.innerHTML = msg ? `<div class="form-error">${esc(msg)}</div>` : "";
  }

  async function submitAuth(form) {
    const btn = form.querySelector("button.btn-primary");
    btn.disabled = true;
    authError("");
    try {
      if (form.id === "f-verify") {
        const code = $("#code").value.trim();
        if (!/^\d{6}$/.test(code)) throw new Error("Enter the 6-digit code from the email.");
        await cognito("ConfirmSignUp", { Username: S.auth.email, ConfirmationCode: code });
        if (S.auth.password) {
          await signIn(S.auth.email, S.auth.password);
          S.auth.password = "";
          toast("Email verified. Welcome to Station Split.");
          go("ride");
        } else {
          S.auth.mode = "signin"; renderAuth(); toast("Email verified. Please sign in.");
        }
        return;
      }
      const email = $("#email").value.trim().toLowerCase();
      const pw = $("#pw").value;
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new Error("Enter a valid email address.");
      if (!pw) throw new Error("Enter your password.");
      if (S.auth.mode === "signup") {
        const name = $("#name").value.trim();
        if (!name) throw new Error("Enter your first name.");
        if (pw.length < 8 || !/\d/.test(pw)) throw new Error("Password must be at least 8 characters and include a number.");
        await cognito("SignUp", { Username: email, Password: pw,
          UserAttributes: [{ Name: "email", Value: email }, { Name: "given_name", Value: name }] });
        S.auth = { mode: "verify", email, password: pw };
        renderAuth();
        return;
      }
      try {
        await signIn(email, pw);
      } catch (e) {
        if (/verify your email/i.test(e.message)) {
          S.auth = { mode: "verify", email, password: pw };
          await cognito("ResendConfirmationCode", { Username: email }).catch(() => {});
          renderAuth();
          return;
        }
        throw e;
      }
      go("ride");
    } catch (e) {
      authError(e.message);
      btn.disabled = false;
    }
  }

  function statusBadge(status) {
    return status === "locked"
      ? `<span class="badge badge-ok">${icon("lock", "sm")} Fixed</span>`
      : `<span class="badge badge-warn">Forming</span>`;
  }

  function personRow(x, { booker = false, isMe = false, block = false } = {}) {
    const name = isMe ? `${x.name} (you)` : x.name;
    const action = block && !isMe
      ? `<button class="btn btn-danger btn-sm" data-action="block" data-id="${esc(x.id)}">${icon("block", "sm")} Block</button>` : "";
    return `<li class="person${isMe ? " is-me" : ""}">
      <span class="avatar">${initials(x.name)}</span>
      <div>
        <div class="p-top"><span class="p-name">${esc(name)}</span>${badges(x)}${booker ? `<span class="badge badge-student">Books the cab</span>` : ""}</div>
        <div class="p-meta">${esc(x.trainNo)} · ${t(x.eta)} · ${esc(zoneName(x.zone))} · ${plural(x.bags, "bag")}</div>
      </div>
      <div>${action}</div>
    </li>`;
  }

  function zoneOptions(station, selected) {
    const city = S.meta.stations[station].city;
    return S.meta.cities[city].zones.map((k) => [k, S.meta.zones[k]])
      .sort((a, b) => a[1].name.localeCompare(b[1].name))
      .map(([k, z]) => `<option value="${k}"${k === selected ? " selected" : ""}>${esc(z.name)}</option>`).join("");
  }

  function cityOptions(selected) {
    return Object.entries(S.meta.cities).map(([id, c]) =>
      `<option value="${id}"${id === selected ? " selected" : ""}>${esc(c.name)}, ${esc(c.state)}</option>`).join("");
  }

  function stationOptions(city, selected) {
    return S.meta.cities[city].stations.map((k) =>
      `<option value="${k}"${k === selected ? " selected" : ""}>${esc(S.meta.stations[k].name)}</option>`).join("");
  }

  function renderPicker() {
    const m = S.meta;
    const last = localStorage.getItem("ss.city");
    const city = m.cities[last] ? last : "";
    app.innerHTML = `
      <div class="page-head"><div><h1>Which station are you arriving at?</h1>
        <p>${Object.keys(m.stations).length} stations across ${Object.keys(m.cities).length} cities. Everyone arriving at the same station is matched together.</p></div></div>
      <section class="card picker">
        <form id="f-pick" class="card-body stack" novalidate>
          <div class="grid-2">
            <div class="field"><label for="city">City</label>
              <select class="select" id="city"><option value=""${city ? "" : " selected"} disabled>Choose a city</option>${cityOptions(city)}</select></div>
            <div class="field"><label for="pick-station">Station</label>
              <select class="select" id="pick-station"${city ? "" : " disabled"}>${city ? stationOptions(city) : `<option>Choose a city first</option>`}</select></div>
          </div>
          <button class="btn btn-primary btn-block" id="pick-go"${city ? "" : " disabled"}>Continue</button>
          <div class="muted small">Testing with friends? Everyone must pick the <strong>same station</strong>, arrive within 30 minutes of each other, and go to areas within 8 km.</div>
        </form>
      </section>`;
  }

  function openStation(code) {
    S.station = code;
    localStorage.setItem("ss.station", code);
    localStorage.setItem("ss.city", S.meta.stations[code].city);
    S.view = null; S.shape = ""; S.lastSig = null; S.chatSig = "";
    render(); refresh();
  }

  /** Replace a section only when its content changed, so buttons aren't swapped out mid-click. */
  const rendered = new WeakMap();
  function setHTML(el, html) {
    if (!el || rendered.get(el) === html) return false;
    el.innerHTML = html;
    rendered.set(el, html);
    return true;
  }

  function renderRide(v, changed) {
    const shape = `ride:${v.station}:${v.me ? v.me.id : "none"}:${v.myPool ? v.myPool.id : "-"}`;
    const st = S.meta.stations[v.station];
    if (S.shape !== shape) {
      S.shape = shape;
      app.innerHTML = `
        <div class="page-head">
          <div><h1>${esc(st.name)}</h1><p>${esc(S.meta.cities[st.city].name)}, ${esc(S.meta.cities[st.city].state)} · <span id="r-clock"></span></p></div>
          <div class="row">${v.me ? "" : `<button class="btn btn-secondary" data-action="change-station">${icon("train", "sm")} Change station</button>`}</div>
        </div>
        ${v.me ? `<div class="ride-grid"><div class="stack"><div id="r-requests"></div><div id="r-status"></div>${v.myPool ? chatShell() : ""}<div id="r-others"></div></div><div class="stack">${toolsCard(v)}${safetyCard()}</div></div>`
               : `<div class="ride-grid"><div>${joinCard(v)}</div><div class="stack"><div id="r-live"></div>${howCard()}</div></div>`}`;
    }
    $("#r-clock").textContent = "Updated " + t(v.now);
    if (v.me) {
      const sig = JSON.stringify([v.myPool, v.me.status]);
      if (setHTML($("#r-status"), statusCard(v)) && S.lastSig && S.lastSig !== sig) $("#r-status .card")?.classList.add("flash");
      S.lastSig = sig;
      setHTML($("#r-others"), othersCard(v));
      setHTML($("#r-requests"), requestsCard(v));
      if (v.myPool) renderChat(v);
    } else {
      S.lastSig = null;
      setHTML($("#r-live"), liveCard(v));
    }
  }

  function joinCard(v) {
    const official = v.user && (v.user.badge === "student" || v.user.badge === "work");
    const trust = official ? "ask" : "any";
    const opt = (val, title, text) => `<label class="choice"><input type="radio" name="trust" value="${val}"${val === trust ? " checked" : ""}><div><strong>${title}</strong><span>${text}</span></div></label>`;
    return `<section class="card">
      <div class="card-head"><h3>Where are you going tonight?</h3></div>
      <form id="f-join" class="card-body stack" novalidate>
        <div class="grid-2">
          <div class="field"><label for="j-train">Train number</label>
            <input class="input" id="j-train" maxlength="12" autocomplete="off" placeholder="e.g. 12302" required>
            <span class="hint" id="j-train-hint">If someone already reported this train, we use their time.</span></div>
          <div class="field"><label for="j-eta">Expected arrival (IST)</label>
            <input class="input" id="j-eta" type="time" value="${hhmm(v.now + 30 * MIN)}" required>
            <span class="hint">Use the latest time from the railway app or announcement.</span></div>
        </div>
        <div class="grid-2">
          <div class="field"><label for="j-zone">Going to</label><select class="select" id="j-zone">${zoneOptions(v.station)}</select></div>
          <div class="field"><label for="j-bags">Bags</label><select class="select" id="j-bags">${[0, 1, 2, 3, 4].map((n) => `<option value="${n}"${n === 1 ? " selected" : ""}>${plural(n, "bag")}</option>`).join("")}</select></div>
        </div>
        <label class="check"><input type="checkbox" id="j-woman"><div><strong>I'm a woman</strong><span>Lets you choose a women-only group.</span></div></label>
        <label class="check hidden" id="j-wonly-row"><input type="checkbox" id="j-wonly"><div><strong>Women-only group</strong><span>Only group me with other women.</span></div></label>
        <fieldset class="choices"><legend>Who can join your group?</legend>
          ${opt("any", "Anyone with a verified email", "Fastest matching.")}
          ${opt("ask", "Ask me about personal emails", "People with a college or work email join automatically. People with only a personal email (Gmail, Yahoo…) appear as a request you can accept or decline.")}
          ${opt("official", "Official emails only", "Only people who signed up with a college or work email. Fewer people will match.")}
          ${official ? "" : `<div class="hint">You signed up with a personal email, so people who chose "Official emails only" won't match with you, and people who chose "Ask me" must accept you first.</div>`}
        </fieldset>
        <button class="btn btn-primary btn-block">${icon("search", "sm")} Find my group</button>
      </form>
    </section>`;
  }

  function liveCard(v) {
    const trains = Object.entries(v.trains).sort((a, b) => a[1].eta - b[1].eta).slice(0, 8);
    return `<section class="card card-pad stack">
      <div class="row"><strong>Right now at this station</strong><span class="spacer"></span><span class="badge badge-ok">Live</span></div>
      <div class="row muted small">${icon("users", "sm")} ${plural(v.waitingCount, "person")} looking · ${plural(v.poolCount, "group")}</div>
      ${trains.length ? `<ul class="trains">${trains.map(([no, tr]) => `<li>${icon("train", "sm")}<div class="t-no">${esc(no)}</div>
        ${tr.updates ? `<span class="badge badge-warn">Updated</span>` : ""}<span class="t-eta">${t(tr.eta)}</span></li>`).join("")}</ul>`
        : `<div class="muted small">No trains reported yet tonight. You could be the first.</div>`}
    </section>`;
  }

  function howCard() {
    const r = S.meta.rules;
    return `<section class="card card-pad stack small">
      <strong>How matching works</strong>
      <div class="muted">Up to ${r.maxRiders} people and ${r.maxBags} bags per cab, arriving within ${r.etaWindowMin} minutes of each other, going to areas within ${r.maxZoneKm} km. You see your co-riders' names as soon as you're grouped. Groups are fixed ${r.lockBeforeMin} minutes before the first arrival.</div>
    </section>`;
  }

  function requestsCard(v) {
    const reqs = v.others.filter((o) => o.request);
    if (!reqs.length) return "";
    return `<section class="card requests">
      <div class="card-head"><h3>${icon("userCheck", "sm")} ${plural(reqs.length, "request")} to share a cab</h3></div>
      <div class="card-body muted small">They fit your trip but signed up with a personal email. Accept to let them join your group, or decline and they'll never be matched with you.</div>
      <ul class="people">${reqs.map((o) => `<li class="person">
        <span class="avatar">${initials(o.name)}</span>
        <div><div class="p-top"><span class="p-name">${esc(o.name)}</span>${badges(o)}</div>
          <div class="p-meta">Arrives ${t(o.eta)} · ${esc(zoneName(o.zone))} · ${plural(o.bags, "bag")}${o.inGroup ? " · in another group" : ""}</div></div>
        <div class="row nowrap">
          <button class="btn btn-primary btn-sm" data-action="approve" data-id="${esc(o.riderId)}">${icon("check", "sm")} Accept</button>
          <button class="btn btn-secondary btn-sm" data-action="decline" data-id="${esc(o.riderId)}">Decline</button>
        </div></li>`).join("")}</ul>
    </section>`;
  }

  function chatShell() {
    return `<section class="card chat">
      <div class="card-head"><h3>${icon("chat", "sm")} Group chat</h3><span class="muted small">only your group can see this</span></div>
      <ol class="chat-list" id="chat-list" aria-live="polite"></ol>
      <form id="f-chat" class="chat-form" novalidate autocomplete="off">
        <input class="input" id="chat-text" maxlength="300" placeholder="e.g. I'm at the main exit, wearing a red jacket" aria-label="Message">
        <button class="btn btn-primary" aria-label="Send">${icon("send", "sm")}<span class="hide-sm">Send</span></button>
      </form>
    </section>`;
  }

  function renderChat(v) {
    const list = $("#chat-list");
    if (!list) return;
    const sig = v.chat.map((x) => x.id).join() + "|" + v.myPool.members.length;
    if (sig === S.chatSig) return;
    const grew = v.chat.length && S.chatSig && !S.chatSig.startsWith(v.chat.map((x) => x.id).join());
    S.chatSig = sig;
    list.innerHTML = v.chat.length ? v.chat.map((x) => {
      const mine = x.rid === v.me.id;
      return `<li class="msg${mine ? " mine" : ""}"><div class="bubble">${mine ? "" : `<span class="from">${esc(x.name)}</span>`}${esc(x.text)}</div><time>${t(x.t)}</time></li>`;
    }).join("") : `<li class="chat-empty">Say hello and agree where to meet. Tip: share what you're wearing, not your phone number.</li>`;
    list.scrollTop = list.scrollHeight;
    if (grew && document.hidden === false) list.closest(".chat").classList.add("flash");
  }

  function othersCard(v) {
    const others = v.others.filter((o) => !o.request);
    if (!others.length && v.others.length) return "";
    if (!others.length) {
      return v.myPool ? "" : `<section class="card card-pad muted small">${icon("info", "sm")} Nobody else has joined this station yet. When someone does, you'll be matched within seconds if your trips fit.</section>`;
    }
    return `<section class="card">
      <div class="card-head"><h3>Others at this station</h3><span class="muted small">names hidden</span></div>
      <ul class="others">${others.map((o) => `<li>
        <span class="o-when">${t(o.eta)}</span>
        <span class="o-where">${esc(zoneName(o.zone))}${o.inGroup ? ` <span class="badge">In a group</span>` : ""}</span>
        <span class="o-why">${esc(o.reason.charAt(0).toUpperCase() + o.reason.slice(1))}</span>
      </li>`).join("")}</ul>
    </section>`;
  }

  function statusCard(v) {
    const me = v.me, p = v.myPool;
    const eta = v.trains[me.trainNo].eta;
    if (!p) {
      return `<section class="card">
        <div class="status-hero"><div class="status-icon wait">${icon("search")}</div><div>
          <h2>Looking for your group</h2>
          <p>Matching you with people arriving between ${t(eta - 30 * MIN)} and ${t(eta + 30 * MIN)} and going within ${S.meta.rules.maxZoneKm} km of ${esc(zoneName(me.zone))}. This page updates every few seconds.</p>
        </div></div>
        <div class="facts">
          <div class="fact"><div class="label">Train</div><div class="value">${esc(me.trainNo)}</div></div>
          <div class="fact"><div class="label">Arrives</div><div class="value">${t(eta)}</div></div>
          <div class="fact"><div class="label">Going to</div><div class="value">${esc(zoneName(me.zone))}</div></div>
        </div>
        <div class="card-body stack">
          ${v.others.some((o) => o.request)
            ? `<div class="notice">${icon("userCheck")}<span>Someone who fits your trip is waiting for your approval. See the request above.</span></div>`
            : `<div class="notice warn">${icon("info")}<span>Nobody fits your trip yet. We'll keep looking until 45 minutes after your train arrives. See below for why others at this station don't match.</span></div>`}
          <div class="muted small">Travelling alone would cost about ${rupees(v.soloFare)}.</div>
        </div>
      </section>`;
    }
    const locked = p.status === "locked";
    const booker = p.members.find((x) => x.id === p.bookerId);
    const iBook = p.bookerId === me.id;
    return `<section class="card">
      <div class="status-hero"><div class="status-icon ${locked ? "locked" : "open"}">${icon(locked ? "lock" : "users")}</div><div>
        <div class="row"><h2>${locked ? "Your group is fixed" : "Group found"}</h2>${statusBadge(p.status)}</div>
        <p>${locked ? "Meet at the pickup point when your train arrives."
                    : `The group is fixed at ${t(p.lockAt)}. Until then, people can still join, and anyone whose train changes may move.`}</p>
      </div></div>
      <ul class="people">${p.members.map((x) => personRow(x, { booker: x.id === p.bookerId, isMe: x.id === me.id, block: true })).join("")}</ul>
      <div class="facts">
        <div class="fact"><div class="label">Pickup point</div><div class="value">${esc(p.meetup)}</div></div>
        <div class="fact"><div class="label">Cab</div><div class="value">${esc(p.cab)}</div><div class="muted small">${plural(p.members.length, "person")}, ${plural(p.bags, "bag")}</div></div>
        <div class="fact"><div class="label">Who books</div><div class="value">${iBook ? "You" : esc(booker.name)}</div><div class="muted small">${iBook ? "Others pay you by UPI" : "Pay them your share by UPI"}</div></div>
      </div>
      <div class="card-body">
        <div class="fare"><span class="muted">Your share</span><span class="you">${rupees(p.fare.perPerson)}</span><span class="muted">instead of <s>${rupees(v.soloFare)}</s> alone</span></div>
        <div class="muted small">Estimate for ~${p.fare.km} km, ${rupees(p.fare.total)} total.${iBook ? " Book one Ola, Uber or prepaid-booth cab once everyone is at the pickup point." : ""}</div>
      </div>
    </section>`;
  }

  function toolsCard(v) {
    return `<section class="card">
      <div class="card-head"><h3>Something changed?</h3></div>
      <form id="f-delay" class="card-body stack" novalidate>
        <div class="field"><label for="d-eta">My train now arrives at</label>
          <input class="input" id="d-eta" type="time" value="${hhmm(v.trains[v.me.trainNo].eta + 30 * MIN)}" required>
          <span class="hint">Updates train ${esc(v.me.trainNo)} for everyone on it. Groups re-form if needed.</span></div>
        <button class="btn btn-secondary btn-block">${icon("clock", "sm")} Update arrival time</button>
      </form>
      <div class="card-body stack">
        <button class="btn btn-secondary btn-block" data-action="share">${icon("share", "sm")} Share my trip with family</button>
        <button class="btn btn-danger btn-block" data-action="leave">${icon("leave", "sm")} Leave · I found another ride</button>
      </div>
    </section>`;
  }

  function safetyCard() {
    return `<section class="card card-pad stack small">
      <strong class="row">${icon("shield", "sm")} Safety</strong>
      <div class="muted">Everyone verifies their email. Only your group sees your first name and chat, and you decide whether people with a personal email can join. Always meet at the station's pickup point, share your trip with family, and block anyone who makes you uncomfortable.</div>
    </section>`;
  }

  // ------------------------------------------------------------------ events
  document.addEventListener("click", async (e) => {
    const goEl = e.target.closest("[data-go]");
    if (goEl) { e.preventDefault(); go(goEl.dataset.go); return; }
    const el = e.target.closest("[data-action]");
    if (!el) return;
    const a = el.dataset.action;
    const v = S.view;
    if (a === "signout") return signOut();
    if (a === "change-station") { S.station = ""; localStorage.removeItem("ss.station"); S.view = null; return render(); }
    if (a === "auth-mode") { S.auth.mode = el.dataset.mode; return renderAuth(); }
    if (a === "resend") {
      try { await cognito("ResendConfirmationCode", { Username: S.auth.email }); toast("A new code is on its way."); }
      catch (err) { authError(err.message); }
      return;
    }
    if (!v) return;
    if (a === "block") {
      if (!confirm("Block this person? You'll never be grouped with them again, and your group will re-form.")) return;
      return act("/block", { station: v.station, riderId: el.dataset.id }, "Blocked. Your group has been re-checked.");
    }
    if (a === "leave") {
      if (!confirm("Leave? Your group will be re-formed without you.")) return;
      return act("/leave", { station: v.station }, "You've left. Safe travels.");
    }
    if (a === "share") return shareTrip(v);
    if (a === "approve") return act("/approve", { station: v.station, riderId: el.dataset.id, accept: true }, "Accepted. They can now join your group.");
    if (a === "decline") {
      if (!confirm("Decline this request? You'll never be matched with this person.")) return;
      return act("/approve", { station: v.station, riderId: el.dataset.id, accept: false }, "Declined.");
    }
  });

  document.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    if (f.id === "f-auth" || f.id === "f-verify") return submitAuth(f);
    if (f.id === "f-pick") { const code = $("#pick-station").value; if (S.meta.stations[code]) openStation(code); return; }
    const v = S.view;
    if (!v) return;
    try {
      if (f.id === "f-join") {
        const train = $("#j-train").value.trim();
        if (!train) throw new Error("Enter your train number.");
        await act("/join", {
          station: v.station, trainNo: train, eta: parseTime($("#j-eta").value, v.now),
          zone: $("#j-zone").value, bags: Number($("#j-bags").value),
          isWoman: $("#j-woman").checked, womenOnly: $("#j-woman").checked && $("#j-wonly").checked,
          trust: (f.querySelector("input[name=trust]:checked") || {}).value || "any",
        });
      } else if (f.id === "f-chat") {
        const input = $("#chat-text"), text = input.value.trim();
        if (!text) return;
        if (await act("/chat", { station: v.station, text })) { input.value = ""; input.focus(); }
      } else if (f.id === "f-delay") {
        await act("/delay", { station: v.station, eta: parseTime($("#d-eta").value, v.now) }, "Arrival time updated.");
      }
    } catch (err) { toast(err.message, "error"); }
  });

  document.addEventListener("change", (e) => {
    if (e.target.id === "city") {
      const sel = $("#pick-station");
      sel.innerHTML = stationOptions(e.target.value);
      sel.disabled = false;
      $("#pick-go").disabled = false;
    }
    if (e.target.id === "j-woman") {
      $("#j-wonly-row").classList.toggle("hidden", !e.target.checked);
      if (!e.target.checked) $("#j-wonly").checked = false;
    }
  });

  document.addEventListener("input", (e) => {
    if (e.target.id !== "j-train" || !S.view) return;
    const known = S.view.trains[e.target.value.trim().toUpperCase()];
    const hint = $("#j-train-hint"), eta = $("#j-eta");
    eta.disabled = !!known;
    if (known) {
      eta.value = hhmm(known.eta);
      hint.textContent = `Already reported: arrives ${t(known.eta)}. If it changes, use "Update arrival time" after joining.`;
    } else {
      hint.textContent = "If someone already reported this train, we use their time.";
    }
  });

  function shareTrip(v) {
    const st = S.meta.stations[v.station], p = v.myPool, me = v.me;
    let text = `I'm on train ${me.trainNo}, arriving ${st.name} at ${t(v.trains[me.trainNo].eta)}, going to ${zoneName(me.zone)}. Sharing a cab via Station Split.`;
    if (p) {
      const others = p.members.filter((x) => x.id !== me.id).map((x) => x.name);
      text += ` ${p.name} with ${others.join(", ")}. Pickup: ${p.meetup}.`;
    } else text += " Still looking for a group.";
    if (navigator.share) navigator.share({ text }).catch(() => {});
    else window.open("https://wa.me/?text=" + encodeURIComponent(text), "_blank", "noopener");
  }

  // ------------------------------------------------------------------ start
  async function start() {
    try {
      const res = await fetch(API + "/meta");
      if (!res.ok) throw new Error();
      S.meta = await res.json();
    } catch {
      app.innerHTML = `<div class="card card-pad loading">Can't reach Station Split right now. Check your connection and reload.</div>`;
      return;
    }
    if (!S.meta.stations[S.station]) S.station = "";
    if (!tokens.get()) S.page = "home";
    render();
    refresh();
    setInterval(() => { if (!document.hidden) refresh(); }, POLL_MS);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
    // Signing in or out in another tab of the same browser profile replaces the shared login:
    // reload so this tab never shows one person's name with another person's ride.
    window.addEventListener("storage", (e) => { if (e.key === "ss.tokens") location.reload(); });
  }
  start();
})();
