const rosterGrid = document.querySelector("#player-grid");
const rosterMessage = document.querySelector("#roster-message");
const rosterCount = document.querySelector("#roster-count");
const rosterFilters = document.querySelectorAll(".roster-filter");

const positionNames = {
  F: "Forward",
  D: "Defense",
  G: "Goaltender"
};

function createTextElement(tagName, className, text) {
  const element = document.createElement(tagName);
  element.className = className;
  element.textContent = text;
  return element;
}

function makePlayerCard(player) {
  const card = document.createElement("a");
  const position = player.position || "other";
  card.className = "player-card";
  card.href = `player.html?player=${encodeURIComponent(player.id)}`;
  card.setAttribute("aria-label", `${player.name} player bio and stats`);
  card.dataset.position = { F: "forward", D: "defense", G: "goalie" }[position] || "other";

  const art = document.createElement("div");
  art.className = "player-art";
  if (player.photo) {
    card.classList.add("has-photo");
    const photo = document.createElement("img");
    photo.className = "player-photo";
    photo.src = player.photo;
    photo.alt = `${player.name} player photo`;
    art.append(photo);
  }

  const crest = document.createElement("img");
  crest.src = "logo.png";
  crest.alt = "";
  art.append(crest);
  const number = Number.isInteger(player.number) ? String(player.number).padStart(2, "0") : "—";
  art.append(createTextElement("span", "player-number", number));

  if (player.captain) {
    const badge = createTextElement("span", "captain-badge", player.captain);
    badge.setAttribute("aria-label", player.captain === "C" ? "Captain" : "Alternate captain");
    art.append(badge);
  }

  const details = document.createElement("div");
  details.className = "player-info";
  const role = positionNames[position] || "Position not listed";
  details.append(createTextElement("p", "player-role", role.toUpperCase()));

  const heading = document.createElement("h2");
  heading.textContent = player.name;
  details.append(heading);

  const meta = document.createElement("p");
  meta.className = "player-meta";
  meta.append(document.createTextNode(player.classYear || "Class not listed"));
  meta.append(createTextElement("span", "", Number.isInteger(player.number) ? `#${player.number}` : "Number not listed"));
  details.append(meta);
  card.append(art, details);
  return card;
}

function applyRosterFilter(selectedPosition) {
  const cards = rosterGrid.querySelectorAll(".player-card");
  cards.forEach((card) => {
    card.hidden = selectedPosition !== "all" && card.dataset.position !== selectedPosition;
  });
  rosterFilters.forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.filter === selectedPosition));
  });
  const visibleCount = [...cards].filter((card) => !card.hidden).length;
  rosterCount.textContent = `${visibleCount} ${visibleCount === 1 ? "player" : "players"} · one team`;
}

async function loadRoster() {
  const response = await fetch("players.json");
  if (!response.ok) {
    throw new Error(`Could not load players.json (${response.status}).`);
  }

  const data = await response.json();
  if (!Array.isArray(data.players)) {
    throw new Error("players.json must contain a players array.");
  }

  const invalidPlayer = data.players.find((player) =>
    !player ||
    typeof player.id !== "string" ||
    !player.id ||
    typeof player.name !== "string" ||
    !player.name ||
    (player.number !== null && !Number.isInteger(player.number)) ||
    typeof player.classYear !== "string"
  );
  if (invalidPlayer) {
    throw new Error("Each player needs an id, name, jersey number, and classYear in players.json.");
  }

  const sortedPlayers = data.players.slice().sort((first, second) => {
    const firstNumber = Number.isInteger(first.number) ? first.number : Number.MAX_SAFE_INTEGER;
    const secondNumber = Number.isInteger(second.number) ? second.number : Number.MAX_SAFE_INTEGER;
    return firstNumber - secondNumber || first.name.localeCompare(second.name);
  });
  const fragment = document.createDocumentFragment();
  sortedPlayers.forEach((player) => fragment.append(makePlayerCard(player)));
  rosterGrid.replaceChildren(fragment);
  rosterMessage.textContent = "";
  applyRosterFilter("all");
  if (location.hash === "#coaches") {
    document.querySelector("#coaches").scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

rosterFilters.forEach((button) => {
  button.addEventListener("click", () => applyRosterFilter(button.dataset.filter));
});

loadRoster().catch((error) => {
  console.error(error);
  rosterMessage.textContent = `Roster unavailable: ${error.message}`;
});
