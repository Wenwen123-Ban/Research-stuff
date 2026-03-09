(function () {
  const state = { auth: null, pendingReserveBook: null };
  function toggleModal(id, show) {
    const el = document.getElementById(id);
    if (el) el.style.display = show ? "flex" : "none";
  }
  const $ = (id) => document.getElementById(id);
  const toast = (m) => {
    const t = $("constructionToast");
    if (t) {
      t.textContent = m;
      t.style.display = "block";
      setTimeout(() => (t.style.display = "none"), 2000);
    }
  };
  function syncSessionUI() {
    const sid = state.auth?.profile?.school_id || "";
    $("landingAccountMenuToggle").textContent = sid
      ? `Logged: ${sid}`
      : "Login";
    $("landingLogoutBtn").style.display = sid ? "inline-block" : "none";
    const h = $("reserveSchoolId");
    if (h) h.value = sid;
  }
  async function submitLandingLogin(isAdmin) {
    if (isAdmin) {
      const school_id = $("adminSchoolId").value.trim(),
        password = $("adminPassword").value;
      const r = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ school_id, password }),
      });
      const d = await r.json();
      if (d.success && d.profile?.is_staff) {
        localStorage.setItem("adminToken", d.token);
        location.href = "/admin";
        return;
      }
      return toast("Admin login failed");
    }
    const school_id = $("userSchoolId").value.trim();
    const r = await fetch("/api/verify_id", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ school_id }),
    });
    const d = await r.json();
    if (!d.success) return toast(d.message || "Login failed");
    state.auth = { token: d.token, profile: d.profile };
    localStorage.setItem("lbas_id", d.profile.school_id);
    localStorage.setItem("lbas_token", d.token);
    syncSessionUI();
    if (state.pendingReserveBook) openReserveModal(state.pendingReserveBook);
  }
  function openReserveModal(book) {
    if (!state.auth) {
      state.pendingReserveBook = book;
      $("userLoginModal").style.display = "block";
      return;
    }
    $("modalBookTitle").textContent = book.title || "";
    $("modalBookNo").textContent = book.book_no || "";
    $("modalBookCategory").textContent = book.category || "";
    $("modalBookStatus").textContent = book.status || "";
    $("reserveSchoolId").value = state.auth.profile.school_id;
    $("bookReserveModal").style.display = "block";
  }
  async function submitLandingReserve() {
    const book = state.pendingReserveBook || {};
    const pickup_schedule = `${$("reservePickupDate").value} ${$("reservePickupTime").value}`;
    const body = {
      book_no: book.book_no,
      school_id: state.auth?.profile?.school_id || $("reserveSchoolId").value,
      borrower_name: state.auth?.profile?.name || "",
      pickup_schedule,
      phone_number: $("reserveContactValue").value,
      contact_type: $("reserveContactType").value,
      request_id: "REQ-" + Date.now().toString(36).toUpperCase(),
      pickup_location: "Landing",
    };
    const r = await fetch("/api/reserve", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: state.auth?.token || "",
      },
      body: JSON.stringify(body),
    });
    const d = await r.json();
    toast(d.success ? "Reserved" : "Failed: " + (d.message || ""));
    if (d.success) $("bookReserveModal").style.display = "none";
  }
  async function boot() {
    const [cards, news, lb, books] = await Promise.all([
      fetch("/api/home_cards").then((r) => r.json()),
      fetch("/api/news_posts").then((r) => r.json()),
      fetch("/api/monthly_leaderboard").then((r) => r.json()),
      fetch("/api/books").then((r) => r.json()),
    ]);
    $("homeCardsGrid").innerHTML =
      (cards || [])
        .map(
          (c) =>
            `<article><h4>${c.title || ""}</h4><p>${c.body || ""}</p></article>`,
        )
        .join("") +
      (books || [])
        .slice(0, 3)
        .map(
          (b) =>
            `<article><h4>${b.title || ""}</h4><p>${b.book_no || ""}</p><button data-book='${b.book_no}'>Reserve</button></article>`,
        )
        .join("");
    document
      .querySelectorAll("[data-book]")
      .forEach((btn) =>
        btn.addEventListener("click", () =>
          openReserveModal(
            (books || []).find(
              (b) => String(b.book_no) === btn.getAttribute("data-book"),
            ),
          ),
        ),
      );
    $("newsDesktopList").innerHTML = (news || [])
      .map((n) => `<article><h4>${n.title || ""}</h4></article>`)
      .join("");
    $("newsMobileStrip").innerHTML = $("newsDesktopList").innerHTML;
    $("landingTopBorrowers").innerHTML = (lb.top_borrowers || [])
      .map((r) => `<li>${r.name} (${r.total_borrowed})</li>`)
      .join("");
    $("landingTopBooks").innerHTML = (lb.top_books || [])
      .map((r) => `<li>${r.title} (${r.total_borrowed})</li>`)
      .join("");
  }
  async function submitSignUp() {
    const pass = $("signUpPassword")?.value || "",
      confirm = $("signUpConfirm")?.value || "";
    if (pass !== confirm) return toast("Passwords do not match");
    const fd = new FormData();
    fd.append("name", $("signUpName")?.value || "");
    fd.append("school_id", $("signUpId")?.value || "");
    fd.append("email", $("signUpEmail")?.value || "");
    fd.append("password", pass);
    const f = $("signUpPhotoFile");
    if (f?.files?.[0]) fd.append("photo", f.files[0]);
    const r = await fetch("/api/register_request", {
      method: "POST",
      body: fd,
    });
    const d = await r.json();
    $("signUpSuccess").hidden = !d.success;
    $("signUpError").hidden = !!d.success;
    $("signUpError").textContent = d.success ? "" : d.message || "Failed";
    if (d.success) {
      $("signUpSuccessEmail").textContent = $("signUpEmail")?.value || "";
    }
  }
  window.toggleModal = toggleModal;
  window.submitLandingLogin = submitLandingLogin;
  window.openAboutModal = () =>
    ($("aboutModalBackdrop").style.display = "flex");
  window.closeAboutModal = () =>
    ($("aboutModalBackdrop").style.display = "none");
  window.openReserveModal = openReserveModal;
  $("reserveSubmitBtn")?.addEventListener("click", submitLandingReserve);
  $("signUpSubmitBtn")?.addEventListener("click", submitSignUp);
  document
    .querySelectorAll("[data-close]")
    .forEach((el) =>
      el.addEventListener("click", () =>
        toggleModal(el.getAttribute("data-close"), false),
      ),
    );
  $("landingLogoutBtn")?.addEventListener("click", () => {
    state.auth = null;
    localStorage.removeItem("lbas_id");
    localStorage.removeItem("lbas_token");
    syncSessionUI();
  });
  boot();
})();
