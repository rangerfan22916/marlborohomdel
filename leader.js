const leaderList = document.querySelector("#leader-list");
const leaderMessage = document.querySelector("#leader-message");
const leaderTitle = document.querySelector("#leader-title");
const leaderDescription = document.querySelector("#leader-description");

const categories = {
  points: {
    title: "Points leaders",
    description: "Skaters ranked by total season points.",
    getValue: (player) => player.stats?.scoring?.points,
    formatValue: (value) => `${value} PTS`,
    statLabel: "Points"
  },
  goals: {
    title: "Goals leaders",
    description: "Skaters ranked by total season goals.",
    getValue: (player) => player.stats?.scoring?.goals,
    formatValue: (value) => `${value} G`,
    statLabel: "Goals"
  },
  assists: {
    title: "Assists leaders",
    description: "Skaters ranked by total season assists.",
    getValue: (player) => player.stats?.scoring?.assists,
    formatValue: (value) => `${value} A`,
    statLabel: "Assists"
  },
  savePercentage: {
    title: "Save percentage leaders",
    description: "Goaltenders ranked by season save percentage.",
    getValue: (player) => player.stats?.goaltending?.savePercentage,
    formatValue: (value) => value,
    statLabel: "SV%"
  }
};

function numericValue(value) {
  if (typeof value !== "string" && typeof value !== "number") return null;
  const normalized = String(value).replace(/,/g, "").replace(/^—$/, "");
  const number = Number(normalized);
  return Number.isFinite(number) ? number : null;
}

async function loadLeaders() {
  const requestedCategory = new URLSearchParams(window.location.search).get("category");
  const category = categories[requestedCategory] ? requestedCategory : "points";
  const config = categories[category];

  document.querySelectorAll(".leader-filter a").forEach((link) => {
    const active = link.dataset.category === category;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });

  leaderTitle.textContent = config.title;
  leaderDescription.textContent = config.description;
  document.title = `${config.title} | Marlboro // Holmdel Ice Hockey`;

  const response = await fetch("players.json", { cache: "no-store" });
  if (!response.ok) throw new Error(`Could not load players.json (${response.status}).`);
  const data = await response.json();
  if (!Array.isArray(data.players)) throw new Error("players.json must contain a players array.");

  const eligible = data.players.filter((player) => {
    if (category === "savePercentage") return player.position === "G" && config.getValue(player);
    return (player.position === "F" || player.position === "D") && config.getValue(player);
  });

  const ranked = eligible
    .map((player) => ({ player, value: numericValue(config.getValue(player)) }))
    .filter(({ value }) => value !== null)
    .sort((first, second) =>
      second.value - first.value ||
      (first.player.number ?? Number.MAX_SAFE_INTEGER) - (second.player.number ?? Number.MAX_SAFE_INTEGER)
    );

  if (!ranked.length) throw new Error(`No ${config.statLabel} rankings are available.`);

  const fragment = document.createDocumentFragment();
  ranked.forEach(({ player, value }, index) => {
    const link = document.createElement("a");
    link.className = "leader-row";
    link.href = `player.html?player=${encodeURIComponent(player.id)}`;

    const rank = document.createElement("span");
    rank.className = "leader-rank";
    rank.textContent = String(index + 1).padStart(2, "0");

    const photo = document.createElement("img");
    photo.className = "leader-photo";
    photo.src = player.photo || "logo.png";
    photo.alt = "";

    const identity = document.createElement("span");
    identity.className = "leader-identity";
    const name = document.createElement("strong");
    name.textContent = player.name;
    const meta = document.createElement("span");
    meta.textContent = `${player.classYear || "Class not listed"} · #${player.number ?? "—"}`;
    identity.append(name, meta);

    const result = document.createElement("strong");
    result.className = "leader-value";
    result.textContent = config.formatValue(category === "savePercentage" ? String(config.getValue(player)) : value);

    link.append(rank, photo, identity, result);
    fragment.append(link);
  });

  leaderList.replaceChildren(fragment);
  leaderList.hidden = false;
  leaderMessage.textContent = "";
  leaderMessage.hidden = true;
}

loadLeaders().catch((error) => {
  console.error(error);
  leaderMessage.textContent = `Rankings unavailable: ${error.message}`;
});
