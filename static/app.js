const state = {
  sessionId: null,
  location: {
    city: "Tashkent",
    country: "Uzbekistan",
    latitude: 41.3111,
    longitude: 69.2797,
    mode: "city",
  },
};

const messagesEl = document.getElementById("messages");
const formEl = document.getElementById("chatForm");
const inputEl = document.getElementById("messageInput");
const sendButtonEl = document.getElementById("sendButton");
const citySelectEl = document.getElementById("citySelect");
const geoButtonEl = document.getElementById("geoButton");
const llmStatusEl = document.getElementById("llmStatus");
const geoStatusEl = document.getElementById("geoStatus");
const progressBarEl = document.getElementById("progressBar");
const progressTextEl = document.getElementById("progressText");
const complaintLabelEl = document.getElementById("complaintLabel");
const triageCardEl = document.getElementById("triageCard");
const factsListEl = document.getElementById("factsList");
const hypothesisListEl = document.getElementById("hypothesisList");
const clinicListEl = document.getElementById("clinicList");
const starterPromptsEl = document.getElementById("starterPrompts");

function renderMessage(role, text) {
  const bubble = document.createElement("div");
  bubble.className = `message ${role}`;
  bubble.textContent = text;
  messagesEl.appendChild(bubble);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function renderStarterPrompts(prompts) {
  starterPromptsEl.innerHTML = "";
  prompts.forEach((prompt) => {
    const chip = document.createElement("button");
    chip.className = "chip";
    chip.type = "button";
    chip.textContent = prompt;
    chip.addEventListener("click", () => {
      inputEl.value = prompt;
      inputEl.focus();
    });
    starterPromptsEl.appendChild(chip);
  });
}

function renderSnapshot(snapshot) {
  const progress = snapshot?.progress?.percent ?? 0;
  progressBarEl.style.width = `${progress}%`;
  progressTextEl.textContent = `${progress}%`;
  complaintLabelEl.textContent = snapshot?.chief_complaint
    ? `Asosiy simptom: ${snapshot.chief_complaint}`
    : "Asosiy simptom hali kiritilmadi.";

  factsListEl.innerHTML = "";
  const facts = snapshot?.facts ?? [];
  renderHypotheses(snapshot?.active_hypotheses ?? []);

  if (!facts.length) {
    factsListEl.innerHTML = '<p class="muted">Savol-javob boshlanganidan keyin structured ma\'lumot shu yerga tushadi.</p>';
    return;
  }

  facts.forEach((fact) => {
    const row = document.createElement("div");
    row.className = "fact-row";
    row.innerHTML = `<span>${fact.label}</span><strong>${fact.value}</strong>`;
    factsListEl.appendChild(row);
  });
}

function renderHypotheses(hypotheses) {
  hypothesisListEl.innerHTML = "";

  if (!hypotheses.length) {
    hypothesisListEl.innerHTML = '<p class="muted">Chat davomida eng ehtimolli holatlar shu yerda yangilanadi.</p>';
    return;
  }

  hypotheses.forEach((hypothesis) => {
    const card = document.createElement("div");
    card.className = "hypothesis-card";
    card.innerHTML = `
      <div class="confidence-row">
        <strong>${hypothesis.label}</strong>
        <span>${hypothesis.confidence_percent}%</span>
      </div>
      <div class="confidence-bar">
        <div class="confidence-fill" style="width: ${hypothesis.confidence_percent}%"></div>
      </div>
      <p class="muted">${hypothesis.summary}</p>
    `;
    hypothesisListEl.appendChild(card);
  });
}

function renderTriage(triage) {
  if (!triage) {
    triageCardEl.className = "triage-card empty";
    triageCardEl.textContent = "Hozircha yakuniy triage yo'q. Chatni davom ettiring.";
    clinicListEl.innerHTML = '<p class="muted">Final triage chiqqach klinika tavsiyalari shu yerda ko\'rinadi.</p>';
    return;
  }

  triageCardEl.className = "triage-card";
  triageCardEl.innerHTML = `
    <div class="urgency-pill ${triage.urgency_tone}">
      ${triage.urgency_label}
    </div>
    <h3>${triage.specialist_label}</h3>
    <p class="muted">${triage.category_label}</p>
    <p>${triage.visit_recommendation}</p>
    <p class="muted">${triage.doctor_explanation}</p>
    <strong>Taxminiy holatlar</strong>
    <ul>${triage.possible_conditions.map((item) => `<li>${item.label} (${item.confidence_percent}%)</li>`).join("")}</ul>
    <strong>Nima uchun shu yo'nalish tanlandi</strong>
    <ul>${triage.reasons.map((item) => `<li>${item}</li>`).join("")}</ul>
    <strong>Keyingi qadamlar</strong>
    <ul>${triage.next_steps.map((item) => `<li>${item}</li>`).join("")}</ul>
    <strong>Darhol murojaat qilish kerak bo'ladigan belgilar</strong>
    <ul>${triage.warning_signs.map((item) => `<li>${item}</li>`).join("")}</ul>
  `;

  clinicListEl.innerHTML = "";
  triage.clinics.forEach((clinic) => {
    const card = document.createElement("div");
    card.className = "clinic-card";
    const distanceLabel =
      clinic.distance_km !== null
        ? `${clinic.distance_km} km`
        : `${clinic.city}, ${clinic.country}`;

    card.innerHTML = `
      <h3>${clinic.name}</h3>
      <div class="clinic-meta">
        <span>${distanceLabel}</span>
        <span>Rating ${clinic.rating}</span>
        <span>${clinic.price_band}</span>
      </div>
      <p class="muted">${clinic.source === "google_maps" ? "Source: Google Maps" : "Source: demo dataset"}</p>
      <p class="muted">${clinic.address}</p>
      <p class="muted">${clinic.open_hours}</p>
      ${clinic.phone_number ? `<p class="muted">${clinic.phone_number}</p>` : ""}
      <ul>${clinic.specialty_labels.slice(0, 4).map((item) => `<li>${item}</li>`).join("")}</ul>
      <a class="clinic-link" href="${clinic.maps_url}" target="_blank" rel="noreferrer">Maps orqali ochish</a>
    `;
    clinicListEl.appendChild(card);
  });
}

function renderLlmStatus(llmStatus) {
  if (!llmStatusEl) {
    return;
  }

  if (!llmStatus) {
    llmStatusEl.textContent = "LLM status noma'lum.";
    return;
  }

  if (llmStatus.enabled) {
    const provider = llmStatus.provider || "llm";
    const summaryModel = llmStatus.summary_model && llmStatus.summary_model !== llmStatus.model
      ? `, summary: ${llmStatus.summary_model}`
      : "";
    llmStatusEl.textContent = `LLM yoqilgan: ${provider} / ${llmStatus.model}${summaryModel}. Savollar va final izoh shu model bilan boyitiladi.`;
    return;
  }

  llmStatusEl.textContent = "LLM o'chik. DEEPSEEK_API_KEY berilmagani uchun rule-based fallback ishlayapti.";
}

function getLocationPayload() {
  return {
    city: state.location.city,
    country: state.location.country,
    latitude: state.location.latitude,
    longitude: state.location.longitude,
    mode: state.location.mode,
  };
}

async function startSession() {
  const response = await fetch("/api/session", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      location: getLocationPayload(),
    }),
  });

  const payload = await response.json();
  state.sessionId = payload.session_id;
  renderMessage("assistant", payload.assistant_message);
  renderSnapshot(payload.snapshot);
  renderTriage(payload.triage);
  renderLlmStatus(payload.llm_status);
  renderStarterPrompts(payload.starter_prompts || []);
  populateCities(payload.city_options || []);
}

function populateCities(options) {
  if (citySelectEl.options.length > 0) {
    return;
  }

  options.forEach((item) => {
    const option = document.createElement("option");
    option.value = `${item.city}|${item.country}`;
    option.textContent = `${item.city}, ${item.country}`;
    option.dataset.latitude = item.latitude;
    option.dataset.longitude = item.longitude;
    if (item.city === state.location.city && item.country === state.location.country) {
      option.selected = true;
    }
    citySelectEl.appendChild(option);
  });
}

async function sendMessage(message) {
  sendButtonEl.disabled = true;
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      session_id: state.sessionId,
      message,
      location: getLocationPayload(),
    }),
  });

  const payload = await response.json();
  state.sessionId = payload.session_id;
  renderMessage("assistant", payload.assistant_message);
  renderSnapshot(payload.snapshot);
  renderTriage(payload.triage);
  renderLlmStatus(payload.llm_status);
  if (payload.starter_prompts?.length) {
    renderStarterPrompts(payload.starter_prompts);
  }
  sendButtonEl.disabled = false;
}

formEl.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = inputEl.value.trim();
  if (!message) {
    return;
  }

  renderMessage("user", message);
  inputEl.value = "";
  await sendMessage(message);
});

citySelectEl.addEventListener("change", (event) => {
  const [city, country] = event.target.value.split("|");
  const selected = event.target.options[event.target.selectedIndex];
  state.location.city = city;
  state.location.country = country;
  state.location.latitude = Number(selected.dataset.latitude);
  state.location.longitude = Number(selected.dataset.longitude);
  state.location.mode = "city";
  geoStatusEl.textContent = `Clinic ranking uchun ${city}, ${country} va Google Maps bias koordinatalari tanlandi.`;
});

geoButtonEl.addEventListener("click", () => {
  if (!navigator.geolocation) {
    geoStatusEl.textContent = "Brauzer geolokatsiyani qo'llamaydi.";
    return;
  }

  geoStatusEl.textContent = "Joylashuv olinmoqda...";
  navigator.geolocation.getCurrentPosition(
    (position) => {
      state.location.latitude = position.coords.latitude;
      state.location.longitude = position.coords.longitude;
      state.location.mode = "browser";
      geoStatusEl.textContent = "Browser location saqlandi. Endi Google Maps natijalari masofa bo'yicha saralanadi.";
    },
    () => {
      geoStatusEl.textContent = "Location olinmadi. Demo city dataset ishlashda davom etadi.";
    },
    {
      enableHighAccuracy: true,
      timeout: 8000,
      maximumAge: 120000,
    }
  );
});

startSession();
